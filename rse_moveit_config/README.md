# rse_moveit_config: MoveIt 2 for the RSE mobile manipulator

Planning groups, controller names, and action types follow Kinova's
`kinova_gen3_lite_moveit_config`, so student MoveIt code written against the
simulator also targets the lab's real Gen3 lite.

| Group | Contents |
|---|---|
| `arm` | `joint_1`..`joint_6`, chain `arm_base_link` -> `tool_frame` |
| `gripper` | `right_finger_bottom_joint` (actuated), `left_finger_bottom_joint` (mimic) |

Named states: `stow`, `ready`, and `vertical` for the arm; `open` (0.0) and
`close` (0.05) for the gripper. The simulated gripper is a parallel jaw, so its
values are meters of travel per finger (see `rse_description`); use the names
rather than raw values so code carries over to the real arm.

| State | Use |
|---|---|
| `stow` | Folded behind the torso with the gripper down: inside the footprint, above the lidar, out of the camera's view. Use before driving. |
| `ready` | Gripper pointing down about 0.42 m ahead of `base_link` and 1.08 m up, above a table. |
| `vertical` | All zeros: arm straight up. |

## Install

The manipulator needs packages the base robot didn't: ros2_control and its
Gazebo plugin, the arm and gripper controllers, the `ros2 control`
command-line tools, and MoveIt. On a ROS 2 Jazzy machine already set up for
the base robot, install them with:

```bash
sudo apt install \
  ros-jazzy-gz-ros2-control \
  ros-jazzy-controller-manager \
  ros-jazzy-ros2-controllers \
  ros-jazzy-gripper-controllers \
  ros-jazzy-ros2controlcli \
  ros-jazzy-moveit
```

`rse_gazebo/scripts/install_dependencies.sh` installs these along with
everything the base robot needs.

After launching, `ros2 control list_controllers` should show three active
controllers. If the arm or gripper controller fails to spawn with its class
missing from "Available classes", the controller packages aren't installed.

## Run

```bash
ros2 launch rse_gazebo warehouse_manipulator.launch.py    # or office_manipulator.launch.py
ros2 launch rse_moveit_config move_group.launch.py        # rviz:=false to skip RViz
```

The warehouse launch spawns the robot facing a pick table, with a 5 cm cube
0.50 m ahead of `base_link`. Every face of the cube carries AprilTag 36h11 ID 1
(0.04 m black square), and the cube is in view of the mast camera. In the
office, the robot spawns at the west end and the cubes are on the south edge
of the conference table, so drive there first.

In RViz's MotionPlanning panel, pick the `arm` group, choose `ready` as the
goal state, then Plan & Execute.

## Design choices

- **No virtual joint.** The model's root is `base_link`, so MoveIt plans the
  arm in the robot's own frame. Nav2 moves the base and MoveIt moves the arm,
  with the base parked while planning. Collision objects can be published in
  any TF frame; MoveIt transforms them into `base_link` when they arrive.
- **KDL IK**, matching Kinova's config. `pick_ik` is a drop-in alternative
  (see `config/kinematics.yaml`).
- **Collision matrix.** The SRDF's `disable_collisions` list came from 10,000
  random arm poses against the collision geometry, the same method the Setup
  Assistant uses. Regenerate it whenever the geometry in `rse_description`
  changes.
- **Speed.** Plans run at 10% of the joint limits by default
  (`joint_limits.yaml`), as in Kinova's config.
