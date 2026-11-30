"""Launch the office world with the RSE mobile manipulator.

The world argument picks another world file from rse_gazebo/worlds;
warehouse_manipulator.launch.py uses it for the warehouse pick table.

Unlike office.launch.py, the robot is not baked into the world file. It is
spawned from the robot_description that robot_state_publisher publishes, so
Gazebo, RViz, and TF all come from the same xacro in rse_description.
"""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, IncludeLaunchDescription,
                            RegisterEventHandler, SetEnvironmentVariable)
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    gazebo_share = Path(get_package_share_directory("rse_gazebo"))
    description_share = Path(get_package_share_directory("rse_description"))
    ros_gz_share = Path(get_package_share_directory("ros_gz_sim"))

    world_file = PathJoinSubstitution([str(gazebo_share / "worlds"),
                                       LaunchConfiguration("world")])
    bridge_file = gazebo_share / "config" / "bridge.yaml"
    rviz_config = gazebo_share / "rviz" / "rse_bot.rviz"
    robot_xacro = description_share / "urdf" / "rse_manipulator.urdf.xacro"
    controllers_file = description_share / "config" / "controllers.yaml"

    use_sim_time = LaunchConfiguration("use_sim_time")
    start_rviz = LaunchConfiguration("rviz")

    robot_description = ParameterValue(
        Command(["xacro ", str(robot_xacro),
                 " controllers_file:=", str(controllers_file)]),
        value_type=str,
    )

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(ros_gz_share / "launch" / "gz_sim.launch.py")),
        launch_arguments={"gz_args": ["-r ", world_file]}.items(),
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        output="screen",
        parameters=[{"robot_description": robot_description,
                     "use_sim_time": use_sim_time}],
    )

    # Same start pad as the original robot. z is wheel_radius plus a little
    # clearance so the robot drops onto its wheels and casters.
    spawn = Node(
        package="ros_gz_sim",
        executable="create",
        output="screen",
        arguments=["-topic", "robot_description", "-name", "rse_bot",
                   "-x", LaunchConfiguration("x"),
                   "-y", LaunchConfiguration("y"),
                   "-Y", LaunchConfiguration("yaw"),
                   "-z", "0.08"],
    )

    bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        name="rse_gz_bridge",
        output="screen",
        parameters=[{"config_file": str(bridge_file)}],
    )

    # gz_ros2_control starts its controller manager when the model is
    # created, so load controllers only after the spawn finishes.
    controllers = Node(
        package="controller_manager",
        executable="spawner",
        output="screen",
        arguments=["joint_state_broadcaster", "joint_trajectory_controller",
                   "gen3_lite_2f_gripper_controller",
                   "--controller-manager-timeout", "60"],
    )
    load_controllers = RegisterEventHandler(
        OnProcessExit(target_action=spawn, on_exit=[controllers]))

    rviz = Node(
        package="rviz2",
        executable="rviz2",
        output="screen",
        arguments=["-d", str(rviz_config)],
        parameters=[{"use_sim_time": use_sim_time}],
        condition=IfCondition(start_rviz),
    )

    return LaunchDescription([
        DeclareLaunchArgument("use_sim_time", default_value="true"),
        DeclareLaunchArgument("rviz", default_value="false"),
        DeclareLaunchArgument("world", default_value="rse_office_manipulation.sdf",
                              description="World file in rse_gazebo/worlds."),
        DeclareLaunchArgument("x", default_value="-8.4"),
        DeclareLaunchArgument("y", default_value="0.0"),
        DeclareLaunchArgument("yaw", default_value="0.0"),
        # For model:// includes (AprilTags, tagged cubes) in the world files.
        SetEnvironmentVariable("GZ_SIM_RESOURCE_PATH", str(gazebo_share / "models")),
        gazebo,
        robot_state_publisher,
        spawn,
        bridge,
        load_controllers,
        rviz,
    ])
