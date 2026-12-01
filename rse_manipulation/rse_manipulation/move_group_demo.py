#!/usr/bin/env python3
"""Move the RSE arm through a short sequence using MoveIt's MoveGroup action.

This is the same pattern as the Nav2 route coordinator from week 9:

    send goal -> was it accepted? -> watch feedback -> act on the result
                                                         |
                                       success: send the next goal
                                       failure: stop and say why

The only new part is what goes INSIDE the goal (see moveit_goals.py).

Run (three terminals):
    ros2 launch rse_gazebo warehouse_manipulator.launch.py
    ros2 launch rse_moveit_config move_group.launch.py
    ros2 run rse_manipulation move_group_demo

Plan without moving (watch the trajectory preview in RViz):
    ros2 run rse_manipulation move_group_demo --ros-args -p plan_only:=true
"""

import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.time import Time

from geometry_msgs.msg import Pose
from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import MoveItErrorCodes
from tf2_ros import Buffer, TransformException, TransformListener

from rse_manipulation.moveit_goals import (
    error_code_name,
    joint_constraints,
    load_named_states,
    make_move_group_goal,
    pose_constraints,
)

# Names from rse_moveit_config (see its README and SRDF)
PLANNING_FRAME = 'base_link'   # the robot model's root; MoveIt plans in this frame
TIP_LINK = 'tool_frame'        # end of the "arm" group's chain

# The sequence to run. Each step is (kind, group, target):
#   ('named',  group, state_name)   -> a <group_state> from the SRDF
#   ('offset', 'arm', (dx, dy, dz)) -> move tool_frame by this many meters
#                                      (in base_link), keeping its orientation
# In the warehouse world, the cube is 0.50 m ahead of base_link on a 0.84 m
# table, and "ready" puts tool_frame about 0.42 m ahead and 1.08 m up, so the
# offset step below hovers the gripper roughly 10 cm over the cube.
SEQUENCE = [
    ('named', 'arm', 'ready'),
    ('named', 'gripper', 'open'),
    ('offset', 'arm', (0.08, 0.0, -0.10)),
    ('named', 'gripper', 'close'),
    ('named', 'arm', 'ready'),
    ('named', 'arm', 'stow'),
]


class MoveGroupDemo(Node):

    def __init__(self):
        super().__init__('move_group_demo')

        # Parameters: knobs we can change from the command line
        self.declare_parameter('plan_only', False)
        self.declare_parameter('velocity_scaling', 0.3)
        self.plan_only = self.get_parameter('plan_only').value
        self.velocity_scaling = self.get_parameter('velocity_scaling').value

        # Named states come from the SRDF, e.g. named['arm']['ready']
        self.named = load_named_states()

        # TF: lets us ask "where is tool_frame right now?" for offset steps
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)

        # The action client. move_group serves MoveGroup on /move_action.
        self.client = ActionClient(self, MoveGroup, 'move_action')

        self.index = 0          # which step of SEQUENCE we're on
        self.state = 'IDLE'     # IDLE -> RUNNING -> DONE or FAILED
        self.last_feedback = ''

        # Start after a short delay so TF has time to fill its buffer.
        self.start_timer = self.create_timer(1.0, self.start)

    # ------------------------------------------------------------------ start
    def start(self):
        self.start_timer.cancel()   # one-shot
        self.get_logger().info('Waiting for move_group (/move_action)...')
        if not self.client.wait_for_server(timeout_sec=10.0):
            self.fail('No /move_action server. Is move_group.launch.py running?')
            return
        self.state = 'RUNNING'
        if self.plan_only:
            self.get_logger().warn(
                'plan_only: the arm will NOT move, so every step plans from '
                'the same start state.')
        self.send_current_step()

    # -------------------------------------------------------------- send goal
    def send_current_step(self):
        if self.index >= len(SEQUENCE):
            self.state = 'DONE'
            self.get_logger().info('Sequence complete')
            return

        kind, group, target = SEQUENCE[self.index]
        try:
            constraints = self.build_constraints(kind, group, target)
        except (KeyError, TransformException) as err:
            self.fail(f'Could not build goal for {SEQUENCE[self.index]}: {err!r}')
            return

        goal = make_move_group_goal(
            group, constraints, PLANNING_FRAME,
            plan_only=self.plan_only,
            velocity_scaling=self.velocity_scaling,
        )

        self.get_logger().info(
            f'[{self.index + 1}/{len(SEQUENCE)}] {group}: {kind} {target}')
        self.last_feedback = ''
        future = self.client.send_goal_async(
            goal, feedback_callback=self.on_feedback)
        future.add_done_callback(self.on_goal_response)

    def build_constraints(self, kind, group, target):
        """Turn one SEQUENCE step into MoveIt goal constraints."""
        if kind == 'named':
            # Joint-space goal: look the joint values up in the SRDF
            return joint_constraints(self.named[group][target])

        if kind == 'offset':
            # Task-space goal: where is the tool now, and where should it go?
            # (Same lookup we did in the TF lecture.)
            now = self.tf_buffer.lookup_transform(
                PLANNING_FRAME, TIP_LINK, Time())
            dx, dy, dz = target
            pose = Pose()
            pose.position.x = now.transform.translation.x + dx
            pose.position.y = now.transform.translation.y + dy
            pose.position.z = now.transform.translation.z + dz
            pose.orientation = now.transform.rotation   # keep current rotation
            return pose_constraints(pose, PLANNING_FRAME, TIP_LINK)

        raise KeyError(f'unknown step kind {kind!r}')

    # ------------------------------------------------------- action callbacks
    def on_goal_response(self, future):
        goal_handle = future.result()
        if not goal_handle.accepted:
            self.fail('Goal rejected by move_group')
            return
        goal_handle.get_result_async().add_done_callback(self.on_result)

    def on_feedback(self, feedback_msg):
        # move_group reports a coarse state string: PLANNING, MONITOR, IDLE...
        state = feedback_msg.feedback.state
        if state != self.last_feedback:      # only log changes
            self.get_logger().info(f'    move_group: {state}')
            self.last_feedback = state

    def on_result(self, future):
        result = future.result().result
        code = result.error_code.val

        if code != MoveItErrorCodes.SUCCESS:
            self.fail(f'Step {self.index + 1} failed: {error_code_name(code)}')
            return

        self.get_logger().info(
            f'    done (planning took {result.planning_time:.2f} s)')
        self.index += 1
        self.send_current_step()

    # ---------------------------------------------------------------- helpers
    def fail(self, why):
        self.state = 'FAILED'
        self.get_logger().error(why)

    def finished(self):
        return self.state in ('DONE', 'FAILED')


def main(args=None):
    rclpy.init(args=args)
    node = MoveGroupDemo()
    # Spin until the sequence finishes (or fails), then exit cleanly.
    while rclpy.ok() and not node.finished():
        rclpy.spin_once(node, timeout_sec=0.1)
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
