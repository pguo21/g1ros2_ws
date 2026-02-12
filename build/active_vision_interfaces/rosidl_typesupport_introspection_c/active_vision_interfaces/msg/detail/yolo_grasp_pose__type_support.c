// generated from rosidl_typesupport_introspection_c/resource/idl__type_support.c.em
// with input from active_vision_interfaces:msg/YoloGraspPose.idl
// generated code does not contain a copyright notice

#include <stddef.h>
#include "active_vision_interfaces/msg/detail/yolo_grasp_pose__rosidl_typesupport_introspection_c.h"
#include "active_vision_interfaces/msg/rosidl_typesupport_introspection_c__visibility_control.h"
#include "rosidl_typesupport_introspection_c/field_types.h"
#include "rosidl_typesupport_introspection_c/identifier.h"
#include "rosidl_typesupport_introspection_c/message_introspection.h"
#include "active_vision_interfaces/msg/detail/yolo_grasp_pose__functions.h"
#include "active_vision_interfaces/msg/detail/yolo_grasp_pose__struct.h"


// Include directives for member types
// Member `object_name`
// Member `object_type`
#include "rosidl_runtime_c/string_functions.h"
// Member `header`
#include "std_msgs/msg/header.h"
// Member `header`
#include "std_msgs/msg/detail/header__rosidl_typesupport_introspection_c.h"
// Member `pose`
#include "geometry_msgs/msg/pose.h"
// Member `pose`
#include "geometry_msgs/msg/detail/pose__rosidl_typesupport_introspection_c.h"

#ifdef __cplusplus
extern "C"
{
#endif

void active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_init_function(
  void * message_memory, enum rosidl_runtime_c__message_initialization _init)
{
  // TODO(karsten1987): initializers are not yet implemented for typesupport c
  // see https://github.com/ros2/ros2/issues/397
  (void) _init;
  active_vision_interfaces__msg__YoloGraspPose__init(message_memory);
}

void active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_fini_function(void * message_memory)
{
  active_vision_interfaces__msg__YoloGraspPose__fini(message_memory);
}

static rosidl_typesupport_introspection_c__MessageMember active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_member_array[6] = {
  {
    "object_id",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_INT32,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(active_vision_interfaces__msg__YoloGraspPose, object_id),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "object_name",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_STRING,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(active_vision_interfaces__msg__YoloGraspPose, object_name),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "object_type",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_STRING,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(active_vision_interfaces__msg__YoloGraspPose, object_type),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "header",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    NULL,  // members of sub message (initialized later)
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(active_vision_interfaces__msg__YoloGraspPose, header),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "pose",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    NULL,  // members of sub message (initialized later)
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(active_vision_interfaces__msg__YoloGraspPose, pose),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "confidence",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_DOUBLE,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(active_vision_interfaces__msg__YoloGraspPose, confidence),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  }
};

static const rosidl_typesupport_introspection_c__MessageMembers active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_members = {
  "active_vision_interfaces__msg",  // message namespace
  "YoloGraspPose",  // message name
  6,  // number of fields
  sizeof(active_vision_interfaces__msg__YoloGraspPose),
  active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_member_array,  // message members
  active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_init_function,  // function to initialize message memory (memory has to be allocated)
  active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_fini_function  // function to terminate message instance (will not free memory)
};

// this is not const since it must be initialized on first access
// since C does not allow non-integral compile-time constants
static rosidl_message_type_support_t active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_type_support_handle = {
  0,
  &active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_members,
  get_message_typesupport_handle_function,
};

ROSIDL_TYPESUPPORT_INTROSPECTION_C_EXPORT_active_vision_interfaces
const rosidl_message_type_support_t *
ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, active_vision_interfaces, msg, YoloGraspPose)() {
  active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_member_array[3].members_ =
    ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, std_msgs, msg, Header)();
  active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_member_array[4].members_ =
    ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, geometry_msgs, msg, Pose)();
  if (!active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_type_support_handle.typesupport_identifier) {
    active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_type_support_handle.typesupport_identifier =
      rosidl_typesupport_introspection_c__identifier;
  }
  return &active_vision_interfaces__msg__YoloGraspPose__rosidl_typesupport_introspection_c__YoloGraspPose_message_type_support_handle;
}
#ifdef __cplusplus
}
#endif
