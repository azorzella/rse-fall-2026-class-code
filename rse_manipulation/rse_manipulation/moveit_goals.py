"""Helpers for building goals for MoveIt's MoveGroup action.

MoveIt's move_group node offers one big action, /move_action
(moveit_msgs/action/MoveGroup). Its goal does NOT say "go to this pose" or
"go to ready". Instead it says:

    "Plan a motion for this planning GROUP so that, at the end, the robot
     satisfies these CONSTRAINTS. Then (optionally) execute it."

A goal can constrain:
  * joint positions  -> JointConstraint       ("joint_2 should be 0.3 rad")
  * where a link is  -> PositionConstraint    ("tool_frame inside this sphere")
  * how it's turned  -> OrientationConstraint ("tool_frame rotated like this")

Everything in this file is just assembling those messages. None of it talks
to ROS; the node in move_group_demo.py does that.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

from geometry_msgs.msg import Pose
from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import (
    BoundingVolume,
    Constraints,
    JointConstraint,
    MoveItErrorCodes,
    OrientationConstraint,
    PositionConstraint,
)
from shape_msgs.msg import SolidPrimitive


# ---------------------------------------------------------------------------
# Named states ("ready", "stow", "open", ...)
# ---------------------------------------------------------------------------
# Named states live in the SRDF (rse_moveit_config/config/rse_manipulator.srdf)
# as <group_state> entries. The MoveGroup action has no "go to named state"
# option, so we read the SRDF ourselves and turn a name into joint values.
# The SRDF stays the single source of truth: change a pose there, not here.

def parse_named_states(srdf_text: str) -> dict:
    """Return {group: {state_name: {joint_name: value}}} from SRDF text."""
    states = {}
    for gs in ET.fromstring(srdf_text).iter('group_state'):
        joints = {j.get('name'): float(j.get('value')) for j in gs.iter('joint')}
        states.setdefault(gs.get('group'), {})[gs.get('name')] = joints
    return states


def load_named_states(package: str = 'rse_moveit_config',
                      srdf: str = 'config/rse_manipulator.srdf') -> dict:
    """Read named states from the SRDF installed with the MoveIt config."""
    # Imported here so parse_named_states() can be tested without ROS.
    from ament_index_python.packages import get_package_share_directory
    path = Path(get_package_share_directory(package)) / srdf
    return parse_named_states(path.read_text())


# ---------------------------------------------------------------------------
# Constraint builders
# ---------------------------------------------------------------------------

def joint_constraints(joint_values: dict, tolerance: float = 0.01) -> Constraints:
    """Goal = 'each listed joint ends within +/- tolerance (rad) of its value'.

    This is joint space: no IK needed, so these goals almost always plan.
    """
    goal = Constraints()
    for name, value in joint_values.items():
        goal.joint_constraints.append(JointConstraint(
            joint_name=name,
            position=value,
            tolerance_above=tolerance,
            tolerance_below=tolerance,
            weight=1.0,
        ))
    return goal


def pose_constraints(pose: Pose, frame: str, link: str,
                     position_tolerance: float = 0.01,
                     orientation_tolerance: float = 0.1) -> Constraints:
    """Goal = 'put `link` at `pose` (expressed in `frame`)'.

    This is task space: MoveIt has to solve IK to find joint angles that put
    the link there, and there may be many solutions or none at all.

    MoveIt has no "exact pose" constraint. A pose goal is two constraints:
      position:    the link's origin must end up inside a small sphere
                   centered on the target (radius = position_tolerance, m)
      orientation: the link's rotation must match within a tolerance
                   about each axis (orientation_tolerance, rad)
    """
    # Position: a tiny sphere around the target point
    region = BoundingVolume()
    region.primitives.append(SolidPrimitive(
        type=SolidPrimitive.SPHERE, dimensions=[position_tolerance]))
    region.primitive_poses.append(pose)

    position = PositionConstraint()
    position.header.frame_id = frame
    position.link_name = link
    position.constraint_region = region
    position.weight = 1.0

    # Orientation: match the target rotation, within tolerance
    orientation = OrientationConstraint()
    orientation.header.frame_id = frame
    orientation.link_name = link
    orientation.orientation = pose.orientation
    orientation.absolute_x_axis_tolerance = orientation_tolerance
    orientation.absolute_y_axis_tolerance = orientation_tolerance
    orientation.absolute_z_axis_tolerance = orientation_tolerance
    orientation.weight = 1.0

    return Constraints(position_constraints=[position],
                       orientation_constraints=[orientation])


# ---------------------------------------------------------------------------
# The full action goal
# ---------------------------------------------------------------------------

def make_move_group_goal(group: str, constraints: Constraints, frame: str,
                         plan_only: bool = False,
                         velocity_scaling: float = 0.3,
                         acceleration_scaling: float = 0.3,
                         planning_time: float = 5.0,
                         attempts: int = 5) -> MoveGroup.Goal:
    """Wrap constraints in a MoveGroup goal: what to plan, and how."""
    goal = MoveGroup.Goal()

    # --- request: the motion planning problem ---
    req = goal.request
    req.group_name = group                    # which joints MoveIt may move
    req.goal_constraints = [constraints]      # where they should end up
    req.start_state.is_diff = True            # start from the robot's CURRENT state
    req.num_planning_attempts = attempts
    req.allowed_planning_time = planning_time  # seconds before giving up
    req.max_velocity_scaling_factor = velocity_scaling        # 0..1 of joint limits
    req.max_acceleration_scaling_factor = acceleration_scaling

    # Bounding box the planner may use. Our arm has no free-floating joint, so
    # this barely matters, but leaving it empty makes move_group warn.
    ws = req.workspace_parameters
    ws.header.frame_id = frame
    ws.min_corner.x = ws.min_corner.y = ws.min_corner.z = -2.0
    ws.max_corner.x = ws.max_corner.y = ws.max_corner.z = 2.0

    # --- planning_options: what to do with the plan ---
    # plan_only=True: plan and show it in RViz, but don't move the robot.
    goal.planning_options.plan_only = plan_only
    return goal


# ---------------------------------------------------------------------------
# Error codes
# ---------------------------------------------------------------------------
# The result carries error_code.val, an int. These are the ones you are most
# likely to see; anything else is printed as its number.

_LIKELY_ERRORS = (
    'SUCCESS', 'FAILURE', 'PLANNING_FAILED', 'INVALID_MOTION_PLAN',
    'CONTROL_FAILED', 'TIMED_OUT', 'PREEMPTED',
    'START_STATE_IN_COLLISION', 'START_STATE_INVALID',
    'GOAL_IN_COLLISION', 'GOAL_CONSTRAINTS_VIOLATED', 'GOAL_STATE_INVALID',
    'INVALID_GROUP_NAME', 'INVALID_GOAL_CONSTRAINTS', 'INVALID_LINK_NAME',
    'FRAME_TRANSFORM_FAILURE', 'NO_IK_SOLUTION',
)
_ERROR_NAMES = {getattr(MoveItErrorCodes, n): n
                for n in _LIKELY_ERRORS if hasattr(MoveItErrorCodes, n)}


def error_code_name(val: int) -> str:
    return _ERROR_NAMES.get(val, f'error code {val}')
