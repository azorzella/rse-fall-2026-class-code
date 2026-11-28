# rse_moveit_config: MoveIt 2 for the RSE mobile manipulator

Planning groups, controller names, and action types follow Kinova's
`kinova_gen3_lite_moveit_config`, so student MoveIt code written against the
simulator also targets the lab's real Gen3 lite.

| Group | Contents |
|---|---|
| `arm` | `joint_1`..`joint_6`, chain `arm_base_link` -> `tool_frame` |
| `gripper` | `right_finger_bottom_joint` (actuated), `left_finger_bottom_joint` (mimic) |

Named states: `stow`, `ready`, and `vertical` for the arm; `open` and `close`
for the gripper.

| State | Use |
|---|---|
| `stow` | Folded behind the torso with the gripper down: inside the footprint, above the lidar, out of the camera's view. Use before driving. |
| `ready` | Gripper pointing down about 0.42 m ahead of `base_link` and 1.08 m up, above a table. |
| `vertical` | All zeros: arm straight up. |

## Run

```bash
ros2 launch rse_gazebo office_manipulator.launch.py
ros2 launch rse_moveit_config move_group.launch.py        # rviz:=false to skip RViz
```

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
