cmake_minimum_required(VERSION 3.10)
project(active_vision_interfaces)

# 1. 查找依赖包
find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)

# 2. 生成消息接口
rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/YoloGraspPose.msg"
  "msg/YoloGraspPoseArray.msg"  # 添加这一行
  DEPENDENCIES std_msgs geometry_msgs
)

# 3. 导出包信息
ament_package()
