"""Launch the warehouse with the RSE mobile manipulator at the pick table.

Same robot, controllers, and bridge as office_manipulator.launch.py. The robot
spawns on the home pad facing the table, with the AprilTag cube about 0.50 m
ahead of base_link, so grasping can be tested without driving first.
"""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description() -> LaunchDescription:
    gazebo_share = Path(get_package_share_directory("rse_gazebo"))
    args = ["use_sim_time", "rviz", "x", "y", "yaw"]

    manipulator = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            str(gazebo_share / "launch" / "office_manipulator.launch.py")),
        launch_arguments=[("world", "rse_warehouse_manipulation.sdf")]
        + [(a, LaunchConfiguration(a)) for a in args],
    )

    return LaunchDescription([
        DeclareLaunchArgument("use_sim_time", default_value="true"),
        DeclareLaunchArgument("rviz", default_value="false"),
        # Home pad, facing the pick table.
        DeclareLaunchArgument("x", default_value="-6.5"),
        DeclareLaunchArgument("y", default_value="-4.9"),
        DeclareLaunchArgument("yaw", default_value="0.0"),
        manipulator,
    ])
