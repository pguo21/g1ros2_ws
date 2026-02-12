// generated from rosidl_generator_c/resource/idl__struct.h.em
// with input from active_vision_interfaces:msg/YoloGraspPoseArray.idl
// generated code does not contain a copyright notice

#ifndef ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE_ARRAY__STRUCT_H_
#define ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE_ARRAY__STRUCT_H_

#ifdef __cplusplus
extern "C"
{
#endif

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>


// Constants defined in the message

// Include directives for member types
// Member 'header'
#include "std_msgs/msg/detail/header__struct.h"
// Member 'detections'
#include "active_vision_interfaces/msg/detail/yolo_grasp_pose__struct.h"

/// Struct defined in msg/YoloGraspPoseArray in the package active_vision_interfaces.
typedef struct active_vision_interfaces__msg__YoloGraspPoseArray
{
  std_msgs__msg__Header header;
  active_vision_interfaces__msg__YoloGraspPose__Sequence detections;
} active_vision_interfaces__msg__YoloGraspPoseArray;

// Struct for a sequence of active_vision_interfaces__msg__YoloGraspPoseArray.
typedef struct active_vision_interfaces__msg__YoloGraspPoseArray__Sequence
{
  active_vision_interfaces__msg__YoloGraspPoseArray * data;
  /// The number of valid items in data
  size_t size;
  /// The number of allocated items in data
  size_t capacity;
} active_vision_interfaces__msg__YoloGraspPoseArray__Sequence;

#ifdef __cplusplus
}
#endif

#endif  // ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE_ARRAY__STRUCT_H_
