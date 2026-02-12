// generated from rosidl_generator_cpp/resource/idl__traits.hpp.em
// with input from active_vision_interfaces:msg/YoloGraspPose.idl
// generated code does not contain a copyright notice

#ifndef ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__TRAITS_HPP_
#define ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__TRAITS_HPP_

#include <stdint.h>

#include <sstream>
#include <string>
#include <type_traits>

#include "active_vision_interfaces/msg/detail/yolo_grasp_pose__struct.hpp"
#include "rosidl_runtime_cpp/traits.hpp"

// Include directives for member types
// Member 'header'
#include "std_msgs/msg/detail/header__traits.hpp"
// Member 'pose'
#include "geometry_msgs/msg/detail/pose__traits.hpp"

namespace active_vision_interfaces
{

namespace msg
{

inline void to_flow_style_yaml(
  const YoloGraspPose & msg,
  std::ostream & out)
{
  out << "{";
  // member: object_id
  {
    out << "object_id: ";
    rosidl_generator_traits::value_to_yaml(msg.object_id, out);
    out << ", ";
  }

  // member: object_name
  {
    out << "object_name: ";
    rosidl_generator_traits::value_to_yaml(msg.object_name, out);
    out << ", ";
  }

  // member: object_type
  {
    out << "object_type: ";
    rosidl_generator_traits::value_to_yaml(msg.object_type, out);
    out << ", ";
  }

  // member: header
  {
    out << "header: ";
    to_flow_style_yaml(msg.header, out);
    out << ", ";
  }

  // member: pose
  {
    out << "pose: ";
    to_flow_style_yaml(msg.pose, out);
    out << ", ";
  }

  // member: confidence
  {
    out << "confidence: ";
    rosidl_generator_traits::value_to_yaml(msg.confidence, out);
  }
  out << "}";
}  // NOLINT(readability/fn_size)

inline void to_block_style_yaml(
  const YoloGraspPose & msg,
  std::ostream & out, size_t indentation = 0)
{
  // member: object_id
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "object_id: ";
    rosidl_generator_traits::value_to_yaml(msg.object_id, out);
    out << "\n";
  }

  // member: object_name
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "object_name: ";
    rosidl_generator_traits::value_to_yaml(msg.object_name, out);
    out << "\n";
  }

  // member: object_type
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "object_type: ";
    rosidl_generator_traits::value_to_yaml(msg.object_type, out);
    out << "\n";
  }

  // member: header
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "header:\n";
    to_block_style_yaml(msg.header, out, indentation + 2);
  }

  // member: pose
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "pose:\n";
    to_block_style_yaml(msg.pose, out, indentation + 2);
  }

  // member: confidence
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "confidence: ";
    rosidl_generator_traits::value_to_yaml(msg.confidence, out);
    out << "\n";
  }
}  // NOLINT(readability/fn_size)

inline std::string to_yaml(const YoloGraspPose & msg, bool use_flow_style = false)
{
  std::ostringstream out;
  if (use_flow_style) {
    to_flow_style_yaml(msg, out);
  } else {
    to_block_style_yaml(msg, out);
  }
  return out.str();
}

}  // namespace msg

}  // namespace active_vision_interfaces

namespace rosidl_generator_traits
{

[[deprecated("use active_vision_interfaces::msg::to_block_style_yaml() instead")]]
inline void to_yaml(
  const active_vision_interfaces::msg::YoloGraspPose & msg,
  std::ostream & out, size_t indentation = 0)
{
  active_vision_interfaces::msg::to_block_style_yaml(msg, out, indentation);
}

[[deprecated("use active_vision_interfaces::msg::to_yaml() instead")]]
inline std::string to_yaml(const active_vision_interfaces::msg::YoloGraspPose & msg)
{
  return active_vision_interfaces::msg::to_yaml(msg);
}

template<>
inline const char * data_type<active_vision_interfaces::msg::YoloGraspPose>()
{
  return "active_vision_interfaces::msg::YoloGraspPose";
}

template<>
inline const char * name<active_vision_interfaces::msg::YoloGraspPose>()
{
  return "active_vision_interfaces/msg/YoloGraspPose";
}

template<>
struct has_fixed_size<active_vision_interfaces::msg::YoloGraspPose>
  : std::integral_constant<bool, false> {};

template<>
struct has_bounded_size<active_vision_interfaces::msg::YoloGraspPose>
  : std::integral_constant<bool, false> {};

template<>
struct is_message<active_vision_interfaces::msg::YoloGraspPose>
  : std::true_type {};

}  // namespace rosidl_generator_traits

#endif  // ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__TRAITS_HPP_
