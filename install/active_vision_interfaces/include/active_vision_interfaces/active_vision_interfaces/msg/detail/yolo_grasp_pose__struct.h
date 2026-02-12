// generated from rosidl_generator_c/resource/idl__struct.h.em
// with input from active_vision_interfaces:msg/YoloGraspPose.idl
// generated code does not contain a copyright notice

#ifndef ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__STRUCT_H_
#define ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__STRUCT_H_

#ifdef __cplusplus
extern "C"
{
#endif

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>


// Constants defined in the message

// Include directives for member types
// Member 'object_name'
// Member 'object_type'
#include "rosidl_runtime_c/string.h"
// Member 'header'
#include "std_msgs/msg/detail/header__struct.h"
// Member 'pose'
#include "geometry_msgs/msg/detail/pose__struct.h"

/// Struct defined in msg/YoloGraspPose in the package active_vision_interfaces.
typedef struct active_vision_interfaces__msg__YoloGraspPose
{
  int32_t object_id;
  rosidl_runtime_c__String object_name;
  rosidl_runtime_c__String object_type;
  std_msgs__msg__Header header;
  geometry_msgs__msg__Pose pose;
  double confidence;
} active_vision_interfaces__msg__YoloGraspPose;

// Struct for a sequence of active_vision_interfaces__msg__YoloGraspPose.
typedef struct active_vision_interfaces__msg__YoloGraspPose__Sequence
{
  active_vision_interfaces__msg__YoloGraspPose * data;
  /// The number of valid items in data
  size_t size;
  /// The number of allocated items in data
  size_t capacity;
} active_vision_interfaces__msg__YoloGraspPose__Sequence;

#ifdef __cplusplus
}
#endif

#endif  // ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__STRUCT_H_
