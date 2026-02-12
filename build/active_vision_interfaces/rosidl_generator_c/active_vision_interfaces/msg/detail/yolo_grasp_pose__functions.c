// generated from rosidl_generator_c/resource/idl__functions.c.em
// with input from active_vision_interfaces:msg/YoloGraspPose.idl
// generated code does not contain a copyright notice
#include "active_vision_interfaces/msg/detail/yolo_grasp_pose__functions.h"

#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#include "rcutils/allocator.h"


// Include directives for member types
// Member `object_name`
// Member `object_type`
#include "rosidl_runtime_c/string_functions.h"
// Member `header`
#include "std_msgs/msg/detail/header__functions.h"
// Member `pose`
#include "geometry_msgs/msg/detail/pose__functions.h"

bool
active_vision_interfaces__msg__YoloGraspPose__init(active_vision_interfaces__msg__YoloGraspPose * msg)
{
  if (!msg) {
    return false;
  }
  // object_id
  // object_name
  if (!rosidl_runtime_c__String__init(&msg->object_name)) {
    active_vision_interfaces__msg__YoloGraspPose__fini(msg);
    return false;
  }
  // object_type
  if (!rosidl_runtime_c__String__init(&msg->object_type)) {
    active_vision_interfaces__msg__YoloGraspPose__fini(msg);
    return false;
  }
  // header
  if (!std_msgs__msg__Header__init(&msg->header)) {
    active_vision_interfaces__msg__YoloGraspPose__fini(msg);
    return false;
  }
  // pose
  if (!geometry_msgs__msg__Pose__init(&msg->pose)) {
    active_vision_interfaces__msg__YoloGraspPose__fini(msg);
    return false;
  }
  // confidence
  return true;
}

void
active_vision_interfaces__msg__YoloGraspPose__fini(active_vision_interfaces__msg__YoloGraspPose * msg)
{
  if (!msg) {
    return;
  }
  // object_id
  // object_name
  rosidl_runtime_c__String__fini(&msg->object_name);
  // object_type
  rosidl_runtime_c__String__fini(&msg->object_type);
  // header
  std_msgs__msg__Header__fini(&msg->header);
  // pose
  geometry_msgs__msg__Pose__fini(&msg->pose);
  // confidence
}

bool
active_vision_interfaces__msg__YoloGraspPose__are_equal(const active_vision_interfaces__msg__YoloGraspPose * lhs, const active_vision_interfaces__msg__YoloGraspPose * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  // object_id
  if (lhs->object_id != rhs->object_id) {
    return false;
  }
  // object_name
  if (!rosidl_runtime_c__String__are_equal(
      &(lhs->object_name), &(rhs->object_name)))
  {
    return false;
  }
  // object_type
  if (!rosidl_runtime_c__String__are_equal(
      &(lhs->object_type), &(rhs->object_type)))
  {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__are_equal(
      &(lhs->header), &(rhs->header)))
  {
    return false;
  }
  // pose
  if (!geometry_msgs__msg__Pose__are_equal(
      &(lhs->pose), &(rhs->pose)))
  {
    return false;
  }
  // confidence
  if (lhs->confidence != rhs->confidence) {
    return false;
  }
  return true;
}

bool
active_vision_interfaces__msg__YoloGraspPose__copy(
  const active_vision_interfaces__msg__YoloGraspPose * input,
  active_vision_interfaces__msg__YoloGraspPose * output)
{
  if (!input || !output) {
    return false;
  }
  // object_id
  output->object_id = input->object_id;
  // object_name
  if (!rosidl_runtime_c__String__copy(
      &(input->object_name), &(output->object_name)))
  {
    return false;
  }
  // object_type
  if (!rosidl_runtime_c__String__copy(
      &(input->object_type), &(output->object_type)))
  {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__copy(
      &(input->header), &(output->header)))
  {
    return false;
  }
  // pose
  if (!geometry_msgs__msg__Pose__copy(
      &(input->pose), &(output->pose)))
  {
    return false;
  }
  // confidence
  output->confidence = input->confidence;
  return true;
}

active_vision_interfaces__msg__YoloGraspPose *
active_vision_interfaces__msg__YoloGraspPose__create()
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  active_vision_interfaces__msg__YoloGraspPose * msg = (active_vision_interfaces__msg__YoloGraspPose *)allocator.allocate(sizeof(active_vision_interfaces__msg__YoloGraspPose), allocator.state);
  if (!msg) {
    return NULL;
  }
  memset(msg, 0, sizeof(active_vision_interfaces__msg__YoloGraspPose));
  bool success = active_vision_interfaces__msg__YoloGraspPose__init(msg);
  if (!success) {
    allocator.deallocate(msg, allocator.state);
    return NULL;
  }
  return msg;
}

void
active_vision_interfaces__msg__YoloGraspPose__destroy(active_vision_interfaces__msg__YoloGraspPose * msg)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (msg) {
    active_vision_interfaces__msg__YoloGraspPose__fini(msg);
  }
  allocator.deallocate(msg, allocator.state);
}


bool
active_vision_interfaces__msg__YoloGraspPose__Sequence__init(active_vision_interfaces__msg__YoloGraspPose__Sequence * array, size_t size)
{
  if (!array) {
    return false;
  }
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  active_vision_interfaces__msg__YoloGraspPose * data = NULL;

  if (size) {
    data = (active_vision_interfaces__msg__YoloGraspPose *)allocator.zero_allocate(size, sizeof(active_vision_interfaces__msg__YoloGraspPose), allocator.state);
    if (!data) {
      return false;
    }
    // initialize all array elements
    size_t i;
    for (i = 0; i < size; ++i) {
      bool success = active_vision_interfaces__msg__YoloGraspPose__init(&data[i]);
      if (!success) {
        break;
      }
    }
    if (i < size) {
      // if initialization failed finalize the already initialized array elements
      for (; i > 0; --i) {
        active_vision_interfaces__msg__YoloGraspPose__fini(&data[i - 1]);
      }
      allocator.deallocate(data, allocator.state);
      return false;
    }
  }
  array->data = data;
  array->size = size;
  array->capacity = size;
  return true;
}

void
active_vision_interfaces__msg__YoloGraspPose__Sequence__fini(active_vision_interfaces__msg__YoloGraspPose__Sequence * array)
{
  if (!array) {
    return;
  }
  rcutils_allocator_t allocator = rcutils_get_default_allocator();

  if (array->data) {
    // ensure that data and capacity values are consistent
    assert(array->capacity > 0);
    // finalize all array elements
    for (size_t i = 0; i < array->capacity; ++i) {
      active_vision_interfaces__msg__YoloGraspPose__fini(&array->data[i]);
    }
    allocator.deallocate(array->data, allocator.state);
    array->data = NULL;
    array->size = 0;
    array->capacity = 0;
  } else {
    // ensure that data, size, and capacity values are consistent
    assert(0 == array->size);
    assert(0 == array->capacity);
  }
}

active_vision_interfaces__msg__YoloGraspPose__Sequence *
active_vision_interfaces__msg__YoloGraspPose__Sequence__create(size_t size)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  active_vision_interfaces__msg__YoloGraspPose__Sequence * array = (active_vision_interfaces__msg__YoloGraspPose__Sequence *)allocator.allocate(sizeof(active_vision_interfaces__msg__YoloGraspPose__Sequence), allocator.state);
  if (!array) {
    return NULL;
  }
  bool success = active_vision_interfaces__msg__YoloGraspPose__Sequence__init(array, size);
  if (!success) {
    allocator.deallocate(array, allocator.state);
    return NULL;
  }
  return array;
}

void
active_vision_interfaces__msg__YoloGraspPose__Sequence__destroy(active_vision_interfaces__msg__YoloGraspPose__Sequence * array)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (array) {
    active_vision_interfaces__msg__YoloGraspPose__Sequence__fini(array);
  }
  allocator.deallocate(array, allocator.state);
}

bool
active_vision_interfaces__msg__YoloGraspPose__Sequence__are_equal(const active_vision_interfaces__msg__YoloGraspPose__Sequence * lhs, const active_vision_interfaces__msg__YoloGraspPose__Sequence * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  if (lhs->size != rhs->size) {
    return false;
  }
  for (size_t i = 0; i < lhs->size; ++i) {
    if (!active_vision_interfaces__msg__YoloGraspPose__are_equal(&(lhs->data[i]), &(rhs->data[i]))) {
      return false;
    }
  }
  return true;
}

bool
active_vision_interfaces__msg__YoloGraspPose__Sequence__copy(
  const active_vision_interfaces__msg__YoloGraspPose__Sequence * input,
  active_vision_interfaces__msg__YoloGraspPose__Sequence * output)
{
  if (!input || !output) {
    return false;
  }
  if (output->capacity < input->size) {
    const size_t allocation_size =
      input->size * sizeof(active_vision_interfaces__msg__YoloGraspPose);
    rcutils_allocator_t allocator = rcutils_get_default_allocator();
    active_vision_interfaces__msg__YoloGraspPose * data =
      (active_vision_interfaces__msg__YoloGraspPose *)allocator.reallocate(
      output->data, allocation_size, allocator.state);
    if (!data) {
      return false;
    }
    // If reallocation succeeded, memory may or may not have been moved
    // to fulfill the allocation request, invalidating output->data.
    output->data = data;
    for (size_t i = output->capacity; i < input->size; ++i) {
      if (!active_vision_interfaces__msg__YoloGraspPose__init(&output->data[i])) {
        // If initialization of any new item fails, roll back
        // all previously initialized items. Existing items
        // in output are to be left unmodified.
        for (; i-- > output->capacity; ) {
          active_vision_interfaces__msg__YoloGraspPose__fini(&output->data[i]);
        }
        return false;
      }
    }
    output->capacity = input->size;
  }
  output->size = input->size;
  for (size_t i = 0; i < input->size; ++i) {
    if (!active_vision_interfaces__msg__YoloGraspPose__copy(
        &(input->data[i]), &(output->data[i])))
    {
      return false;
    }
  }
  return true;
}
