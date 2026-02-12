#!/usr/bin/env python3
from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        # YOLO Grasp Pose Publisher Node
        Node(
            package='active_vision_pkg',
            executable='grasp_pose_publisher',
            name='yolo_grasp_publisher',
            output='screen',
            parameters=[],
            remappings=[],
        ),
    ])
