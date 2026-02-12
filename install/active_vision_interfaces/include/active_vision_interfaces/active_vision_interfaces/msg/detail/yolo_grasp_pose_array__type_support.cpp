// generated from rosidl_typesupport_introspection_cpp/resource/idl__type_support.cpp.em
// with input from active_vision_interfaces:msg/YoloGraspPoseArray.idl
// generated code does not contain a copyright notice

#include "array"
#include "cstddef"
#include "string"
#include "vector"
#include "rosidl_runtime_c/message_type_support_struct.h"
#include "rosidl_typesupport_cpp/message_type_support.hpp"
#include "rosidl_typesupport_interface/macros.h"
#include "active_vision_interfaces/msg/detail/yolo_grasp_pose_array__struct.hpp"
#include "rosidl_typesupport_introspection_cpp/field_types.hpp"
#include "rosidl_typesupport_introspection_cpp/identifier.hpp"
#include "rosidl_typesupport_introspection_cpp/message_introspection.hpp"
#include "rosidl_typesupport_introspection_cpp/message_type_support_decl.hpp"
#include "rosidl_typesupport_introspection_cpp/visibility_control.h"

namespace active_vision_interfaces
{

namespace msg
{

namespace rosidl_typesupport_introspection_cpp
{

void YoloGraspPoseArray_init_function(
  void * message_memory, rosidl_runtime_cpp::MessageInitialization _init)
{
  new (message_memory) active_vision_interfaces::msg::YoloGraspPoseArray(_init);
}

void YoloGraspPoseArray_fini_function(void * message_memory)
{
  auto typed_message = static_cast<active_vision_interfaces::msg::YoloGraspPoseArray *>(message_memory);
  typed_message->~YoloGraspPoseArray();
}

size_t size_function__YoloGraspPoseArray__detections(const void * untyped_member)
{
  const auto * member = reinterpret_cast<const std::vector<active_vision_interfaces::msg::YoloGraspPose> *>(untyped_member);
  return member->size();
}

const void * get_const_function__YoloGraspPoseArray__detections(const void * untyped_member, size_t index)
{
  const auto & member =
    *reinterpret_cast<const std::vector<active_vision_interfaces::msg::YoloGraspPose> *>(untyped_member);
  return &member[index];
}

void * get_function__YoloGraspPoseArray__detections(void * untyped_member, size_t index)
{
  auto & member =
    *reinterpret_cast<std::vector<active_vision_interfaces::msg::YoloGraspPose> *>(untyped_member);
  return &member[index];
}

void fetch_function__YoloGraspPoseArray__detections(
  const void * untyped_member, size_t index, void * untyped_value)
{
  const auto & item = *reinterpret_cast<const active_vision_interfaces::msg::YoloGraspPose *>(
    get_const_function__YoloGraspPoseArray__detections(untyped_member, index));
  auto & value = *reinterpret_cast<active_vision_interfaces::msg::YoloGraspPose *>(untyped_value);
  value = item;
}

void assign_function__YoloGraspPoseArray__detections(
  void * untyped_member, size_t index, const void * untyped_value)
{
  auto & item = *reinterpret_cast<active_vision_interfaces::msg::YoloGraspPose *>(
    get_function__YoloGraspPoseArray__detections(untyped_member, index));
  const auto & value = *reinterpret_cast<const active_vision_interfaces::msg::YoloGraspPose *>(untyped_value);
  item = value;
}

void resize_function__YoloGraspPoseArray__detections(void * untyped_member, size_t size)
{
  auto * member =
    reinterpret_cast<std::vector<active_vision_interfaces::msg::YoloGraspPose> *>(untyped_member);
  member->resize(size);
}

static const ::rosidl_typesupport_introspection_cpp::MessageMember YoloGraspPoseArray_message_member_array[2] = {
  {
    "header",  // name
    ::rosidl_typesupport_introspection_cpp::ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    ::rosidl_typesupport_introspection_cpp::get_message_type_support_handle<std_msgs::msg::Header>(),  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(active_vision_interfaces::msg::YoloGraspPoseArray, header),  // bytes offset in struct
    nullptr,  // default value
    nullptr,  // size() function pointer
    nullptr,  // get_const(index) function pointer
    nullptr,  // get(index) function pointer
    nullptr,  // fetch(index, &value) function pointer
    nullptr,  // assign(index, value) function pointer
    nullptr  // resize(index) function pointer
  },
  {
    "detections",  // name
    ::rosidl_typesupport_introspection_cpp::ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    ::rosidl_typesupport_introspection_cpp::get_message_type_support_handle<active_vision_interfaces::msg::YoloGraspPose>(),  // members of sub message
    true,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(active_vision_interfaces::msg::YoloGraspPoseArray, detections),  // bytes offset in struct
    nullptr,  // default value
    size_function__YoloGraspPoseArray__detections,  // size() function pointer
    get_const_function__YoloGraspPoseArray__detections,  // get_const(index) function pointer
    get_function__YoloGraspPoseArray__detections,  // get(index) function pointer
    fetch_function__YoloGraspPoseArray__detections,  // fetch(index, &value) function pointer
    assign_function__YoloGraspPoseArray__detections,  // assign(index, value) function pointer
    resize_function__YoloGraspPoseArray__detections  // resize(index) function pointer
  }
};

static const ::rosidl_typesupport_introspection_cpp::MessageMembers YoloGraspPoseArray_message_members = {
  "active_vision_interfaces::msg",  // message namespace
  "YoloGraspPoseArray",  // message name
  2,  // number of fields
  sizeof(active_vision_interfaces::msg::YoloGraspPoseArray),
  YoloGraspPoseArray_message_member_array,  // message members
  YoloGraspPoseArray_init_function,  // function to initialize message memory (memory has to be allocated)
  YoloGraspPoseArray_fini_function  // function to terminate message instance (will not free memory)
};

static const rosidl_message_type_support_t YoloGraspPoseArray_message_type_support_handle = {
  ::rosidl_typesupport_introspection_cpp::typesupport_identifier,
  &YoloGraspPoseArray_message_members,
  get_message_typesupport_handle_function,
};

}  // namespace rosidl_typesupport_introspection_cpp

}  // namespace msg

}  // namespace active_vision_interfaces


namespace rosidl_typesupport_introspection_cpp
{

template<>
ROSIDL_TYPESUPPORT_INTROSPECTION_CPP_PUBLIC
const rosidl_message_type_support_t *
get_message_type_support_handle<active_vision_interfaces::msg::YoloGraspPoseArray>()
{
  return &::active_vision_interfaces::msg::rosidl_typesupport_introspection_cpp::YoloGraspPoseArray_message_type_support_handle;
}

}  // namespace rosidl_typesupport_introspection_cpp

#ifdef __cplusplus
extern "C"
{
#endif

ROSIDL_TYPESUPPORT_INTROSPECTION_CPP_PUBLIC
const rosidl_message_type_support_t *
ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_cpp, active_vision_interfaces, msg, YoloGraspPoseArray)() {
  return &::active_vision_interfaces::msg::rosidl_typesupport_introspection_cpp::YoloGraspPoseArray_message_type_support_handle;
}

#ifdef __cplusplus
}
#endif
