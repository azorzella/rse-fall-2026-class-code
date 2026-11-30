"""Start MoveIt's move_group (and optionally RViz) for the RSE manipulator.

Run the robot first, in simulation or on hardware, then this:

    ros2 launch rse_gazebo office_manipulator.launch.py
    ros2 launch rse_moveit_config move_group.launch.py

move_group uses the same xacro as Gazebo and robot_state_publisher, and
sends plans to the controllers named in config/moveit_controllers.yaml.
"""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from moveit_configs_utils import MoveItConfigsBuilder


def generate_launch_description() -> LaunchDescription:
    description_share = Path(get_package_share_directory("rse_description"))
    moveit_share = Path(get_package_share_directory("rse_moveit_config"))

    moveit_config = (
        MoveItConfigsBuilder("rse_manipulator", package_name="rse_moveit_config")
        .robot_description(
            file_path=str(description_share / "urdf" / "rse_manipulator.urdf.xacro"),
            mappings={
                "sim": "true",
                "controllers_file": str(description_share / "config" / "controllers.yaml"),
            },
        )
        .robot_description_semantic(file_path="config/rse_manipulator.srdf")
        .robot_description_kinematics(file_path="config/kinematics.yaml")
        .joint_limits(file_path="config/joint_limits.yaml")
        .trajectory_execution(file_path="config/moveit_controllers.yaml")
        .planning_pipelines(
            default_planning_pipeline="ompl",
            pipelines=["ompl", "pilz_industrial_motion_planner"],
        )
        .pilz_cartesian_limits(file_path="config/pilz_cartesian_limits.yaml")
        .planning_scene_monitor(
            publish_robot_description=True,
            publish_robot_description_semantic=True,
        )
        .to_moveit_configs()
    )

    use_sim_time = {"use_sim_time": LaunchConfiguration("use_sim_time")}

    move_group = Node(
        package="moveit_ros_move_group",
        executable="move_group",
        output="screen",
        parameters=[moveit_config.to_dict(), use_sim_time],
    )

    rviz = Node(
        package="rviz2",
        executable="rviz2",
        output="log",
        arguments=["-d", str(moveit_share / "config" / "moveit.rviz")],
        parameters=[
            moveit_config.robot_description,
            moveit_config.robot_description_semantic,
            moveit_config.robot_description_kinematics,
            moveit_config.planning_pipelines,
            moveit_config.joint_limits,
            use_sim_time,
        ],
        condition=IfCondition(LaunchConfiguration("rviz")),
    )

    return LaunchDescription([
        DeclareLaunchArgument("use_sim_time", default_value="true",
                              description="false on the real robot"),
        DeclareLaunchArgument("rviz", default_value="true"),
        move_group,
        rviz,
    ])
