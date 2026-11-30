# rse_manipulation: commanding the arm through MoveIt

Class code for the first manipulation lecture. `move_group_demo` is an action
client for MoveIt's `move_group` node. It walks the arm through a short
sequence (ready, open gripper, hover over the cube, close, ready, stow), using
the same goal / feedback / result pattern as the Nav2 route coordinator.

| File | What it shows |
|---|---|
| `rse_manipulation/move_group_demo.py` | The node: action client, step sequence, callbacks |
| `rse_manipulation/moveit_goals.py` | Building MoveGroup goals: named states from the SRDF, joint goals, pose goals, error codes |

## Install

Needs MoveIt, TF for Python, and the RSE manipulator packages
(`rse_description`, `rse_gazebo`, `rse_moveit_config`). On ROS 2 Jazzy:

```bash
sudo apt install \
  ros-jazzy-moveit \
  ros-jazzy-tf2-ros-py \
  ros-jazzy-gz-ros2-control \
  ros-jazzy-controller-manager \
  ros-jazzy-ros2-controllers \
  ros-jazzy-gripper-controllers \
  ros-jazzy-ros2controlcli
```

`rse_gazebo/scripts/install_dependencies.sh` installs all of these. Then build:

```bash
colcon build --packages-up-to rse_manipulation
source install/setup.bash
```

## Run

Three terminals:

```bash
ros2 launch rse_gazebo warehouse_manipulator.launch.py
ros2 launch rse_moveit_config move_group.launch.py
ros2 run rse_manipulation move_group_demo
```

To plan without moving (RViz shows each planned trajectory):

```bash
ros2 run rse_manipulation move_group_demo --ros-args -p plan_only:=true
```

To slow it down: `-p velocity_scaling:=0.1`.

## Things to inspect while it runs

```bash
ros2 action list -t                       # /move_action is MoveGroup
ros2 action info /move_action             # who serves it, who is a client
ros2 control list_controllers             # what move_group hands trajectories to
ros2 run tf2_ros tf2_echo base_link tool_frame
```

## Things to try

- Change `SEQUENCE` in `move_group_demo.py` and run it again.
- Ask for a state that doesn't exist (`'reday'`): the node stops before it
  ever sends a goal.
- Ask for an offset the arm can't reach (`(0.6, 0.0, 0.0)`): planning fails,
  and the error code says why.
- Lower the offset step until the gripper would go into the table. MoveIt
  plans it anyway: the table isn't in the planning scene, so as far as
  MoveIt knows, there's nothing there.
