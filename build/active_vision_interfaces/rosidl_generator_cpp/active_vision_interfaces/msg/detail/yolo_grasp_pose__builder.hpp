// generated from rosidl_generator_cpp/resource/idl__builder.hpp.em
// with input from active_vision_interfaces:msg/YoloGraspPose.idl
// generated code does not contain a copyright notice

#ifndef ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__BUILDER_HPP_
#define ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__BUILDER_HPP_

#include <algorithm>
#include <utility>

#include "active_vision_interfaces/msg/detail/yolo_grasp_pose__struct.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


namespace active_vision_interfaces
{

namespace msg
{

namespace builder
{

class Init_YoloGraspPose_confidence
{
public:
  explicit Init_YoloGraspPose_confidence(::active_vision_interfaces::msg::YoloGraspPose & msg)
  : msg_(msg)
  {}
  ::active_vision_interfaces::msg::YoloGraspPose confidence(::active_vision_interfaces::msg::YoloGraspPose::_confidence_type arg)
  {
    msg_.confidence = std::move(arg);
    return std::move(msg_);
  }

private:
  ::active_vision_interfaces::msg::YoloGraspPose msg_;
};

class Init_YoloGraspPose_pose
{
public:
  explicit Init_YoloGraspPose_pose(::active_vision_interfaces::msg::YoloGraspPose & msg)
  : msg_(msg)
  {}
  Init_YoloGraspPose_confidence pose(::active_vision_interfaces::msg::YoloGraspPose::_pose_type arg)
  {
    msg_.pose = std::move(arg);
    return Init_YoloGraspPose_confidence(msg_);
  }

private:
  ::active_vision_interfaces::msg::YoloGraspPose msg_;
};

class Init_YoloGraspPose_header
{
public:
  explicit Init_YoloGraspPose_header(::active_vision_interfaces::msg::YoloGraspPose & msg)
  : msg_(msg)
  {}
  Init_YoloGraspPose_pose header(::active_vision_interfaces::msg::YoloGraspPose::_header_type arg)
  {
    msg_.header = std::move(arg);
    return Init_YoloGraspPose_pose(msg_);
  }

private:
  ::active_vision_interfaces::msg::YoloGraspPose msg_;
};

class Init_YoloGraspPose_object_type
{
public:
  explicit Init_YoloGraspPose_object_type(::active_vision_interfaces::msg::YoloGraspPose & msg)
  : msg_(msg)
  {}
  Init_YoloGraspPose_header object_type(::active_vision_interfaces::msg::YoloGraspPose::_object_type_type arg)
  {
    msg_.object_type = std::move(arg);
    return Init_YoloGraspPose_header(msg_);
  }

private:
  ::active_vision_interfaces::msg::YoloGraspPose msg_;
};

class Init_YoloGraspPose_object_name
{
public:
  explicit Init_YoloGraspPose_object_name(::active_vision_interfaces::msg::YoloGraspPose & msg)
  : msg_(msg)
  {}
  Init_YoloGraspPose_object_type object_name(::active_vision_interfaces::msg::YoloGraspPose::_object_name_type arg)
  {
    msg_.object_name = std::move(arg);
    return Init_YoloGraspPose_object_type(msg_);
  }

private:
  ::active_vision_interfaces::msg::YoloGraspPose msg_;
};

class Init_YoloGraspPose_object_id
{
public:
  Init_YoloGraspPose_object_id()
  : msg_(::rosidl_runtime_cpp::MessageInitialization::SKIP)
  {}
  Init_YoloGraspPose_object_name object_id(::active_vision_interfaces::msg::YoloGraspPose::_object_id_type arg)
  {
    msg_.object_id = std::move(arg);
    return Init_YoloGraspPose_object_name(msg_);
  }

private:
  ::active_vision_interfaces::msg::YoloGraspPose msg_;
};

}  // namespace builder

}  // namespace msg

template<typename MessageType>
auto build();

template<>
inline
auto build<::active_vision_interfaces::msg::YoloGraspPose>()
{
  return active_vision_interfaces::msg::builder::Init_YoloGraspPose_object_id();
}

}  // namespace active_vision_interfaces

#endif  // ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__BUILDER_HPP_
