// generated from rosidl_generator_cpp/resource/idl__builder.hpp.em
// with input from active_vision_interfaces:msg/YoloGraspPoseArray.idl
// generated code does not contain a copyright notice

#ifndef ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE_ARRAY__BUILDER_HPP_
#define ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE_ARRAY__BUILDER_HPP_

#include <algorithm>
#include <utility>

#include "active_vision_interfaces/msg/detail/yolo_grasp_pose_array__struct.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


namespace active_vision_interfaces
{

namespace msg
{

namespace builder
{

class Init_YoloGraspPoseArray_detections
{
public:
  explicit Init_YoloGraspPoseArray_detections(::active_vision_interfaces::msg::YoloGraspPoseArray & msg)
  : msg_(msg)
  {}
  ::active_vision_interfaces::msg::YoloGraspPoseArray detections(::active_vision_interfaces::msg::YoloGraspPoseArray::_detections_type arg)
  {
    msg_.detections = std::move(arg);
    return std::move(msg_);
  }

private:
  ::active_vision_interfaces::msg::YoloGraspPoseArray msg_;
};

class Init_YoloGraspPoseArray_header
{
public:
  Init_YoloGraspPoseArray_header()
  : msg_(::rosidl_runtime_cpp::MessageInitialization::SKIP)
  {}
  Init_YoloGraspPoseArray_detections header(::active_vision_interfaces::msg::YoloGraspPoseArray::_header_type arg)
  {
    msg_.header = std::move(arg);
    return Init_YoloGraspPoseArray_detections(msg_);
  }

private:
  ::active_vision_interfaces::msg::YoloGraspPoseArray msg_;
};

}  // namespace builder

}  // namespace msg

template<typename MessageType>
auto build();

template<>
inline
auto build<::active_vision_interfaces::msg::YoloGraspPoseArray>()
{
  return active_vision_interfaces::msg::builder::Init_YoloGraspPoseArray_header();
}

}  // namespace active_vision_interfaces

#endif  // ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE_ARRAY__BUILDER_HPP_
