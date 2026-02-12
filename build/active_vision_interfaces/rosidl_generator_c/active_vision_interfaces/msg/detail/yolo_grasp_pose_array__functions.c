// generated from rosidl_generator_c/resource/idl__functions.c.em
// with input from active_vision_interfaces:msg/YoloGraspPoseArray.idl
// generated code does not contain a copyright notice
#include "active_vision_interfaces/msg/detail/yolo_grasp_pose_array__functions.h"

#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#include "rcutils/allocator.h"


// Include directives for member types
// Member `header`
#include "std_msgs/msg/detail/header__functions.h"
// Member `detections`
#include "active_vision_interfaces/msg/detail/yolo_grasp_pose__functions.h"

bool
active_vision_interfaces__msg__YoloGraspPoseArray__init(active_vision_interfaces__msg__YoloGraspPoseArray * msg)
{
  if (!msg) {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__init(&msg->header)) {
    active_vision_interfaces__msg__YoloGraspPoseArray__fini(msg);
    return false;
  }
  // detections
  if (!active_vision_interfaces__msg__YoloGraspPose__Sequence__init(&msg->detections, 0)) {
    active_vision_interfaces__msg__YoloGraspPoseArray__fini(msg);
    return false;
  }
  return true;
}

void
active_vision_interfaces__msg__YoloGraspPoseArray__fini(active_vision_interfaces__msg__YoloGraspPoseArray * msg)
{
  if (!msg) {
    return;
  }
  // header
  std_msgs__msg__Header__fini(&msg->header);
  // detections
  active_vision_interfaces__msg__YoloGraspPose__Sequence__fini(&msg->detections);
}

bool
active_vision_interfaces__msg__YoloGraspPoseArray__are_equal(const active_vision_interfaces__msg__YoloGraspPoseArray * lhs, const active_vision_interfaces__msg__YoloGraspPoseArray * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__are_equal(
      &(lhs->header), &(rhs->header)))
  {
    return false;
  }
  // detections
  if (!active_vision_interfaces__msg__YoloGraspPose__Sequence__are_equal(
      &(lhs->detections), &(rhs->detections)))
  {
    return false;
  }
  return true;
}

bool
active_vision_interfaces__msg__YoloGraspPoseArray__copy(
  const active_vision_interfaces__msg__YoloGraspPoseArray * input,
  active_vision_interfaces__msg__YoloGraspPoseArray * output)
{
  if (!input || !output) {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__copy(
      &(input->header), &(output->header)))
  {
    return false;
  }
  // detections
  if (!active_vision_interfaces__msg__YoloGraspPose__Sequence__copy(
      &(input->detections), &(output->detections)))
  {
    return false;
  }
  return true;
}

active_vision_interfaces__msg__YoloGraspPoseArray *
active_vision_interfaces__msg__YoloGraspPoseArray__create()
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  active_vision_interfaces__msg__YoloGraspPoseArray * msg = (active_vision_interfaces__msg__YoloGraspPoseArray *)allocator.allocate(sizeof(active_vision_interfaces__msg__YoloGraspPoseArray), allocator.state);
  if (!msg) {
    return NULL;
  }
  memset(msg, 0, sizeof(active_vision_interfaces__msg__YoloGraspPoseArray));
  bool success = active_vision_interfaces__msg__YoloGraspPoseArray__init(msg);
  if (!success) {
    allocator.deallocate(msg, allocator.state);
    return NULL;
  }
  return msg;
}

void
active_vision_interfaces__msg__YoloGraspPoseArray__destroy(active_vision_interfaces__msg__YoloGraspPoseArray * msg)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (msg) {
    active_vision_interfaces__msg__YoloGraspPoseArray__fini(msg);
  }
  allocator.deallocate(msg, allocator.state);
}


bool
active_vision_interfaces__msg__YoloGraspPoseArray__Sequence__init(active_vision_interfaces__msg__YoloGraspPoseArray__Sequence * array, size_t size)
{
  if (!array) {
    return false;
  }
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  active_vision_interfaces__msg__YoloGraspPoseArray * data = NULL;

  if (size) {
    data = (active_vision_interfaces__msg__YoloGraspPoseArray *)allocator.zero_allocate(size, sizeof(active_vision_interfaces__msg__YoloGraspPoseArray), allocator.state);
    if (!data) {
      return false;
    }
    // initialize all array elements
    size_t i;
    for (i = 0; i < size; ++i) {
      bool success = active_vision_interfaces__msg__YoloGraspPoseArray__init(&data[i]);
      if (!success) {
        break;
      }
    }
    if (i < size) {
      // if initialization failed finalize the already initialized array elements
      for (; i > 0; --i) {
        active_vision_interfaces__msg__YoloGraspPoseArray__fini(&data[i - 1]);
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
active_vision_interfaces__msg__YoloGraspPoseArray__Sequence__fini(active_vision_interfaces__msg__YoloGraspPoseArray__Sequence * array)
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
      active_vision_interfaces__msg__YoloGraspPoseArray__fini(&array->data[i]);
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

active_vision_interfaces__msg__YoloGraspPoseArray__Sequence *
active_vision_interfaces__msg__YoloGraspPoseArray__Sequence__create(size_t size)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  active_vision_interfaces__msg__YoloGraspPoseArray__Sequence * array = (active_vision_interfaces__msg__YoloGraspPoseArray__Sequence *)allocator.allocate(sizeof(active_vision_interfaces__msg__YoloGraspPoseArray__Sequence), allocator.state);
  if (!array) {
    return NULL;
  }
  bool success = active_vision_interfaces__msg__YoloGraspPoseArray__Sequence__init(array, size);
  if (!success) {
    allocator.deallocate(array, allocator.state);
    return NULL;
  }
  return array;
}

void
active_vision_interfaces__msg__YoloGraspPoseArray__Sequence__destroy(active_vision_interfaces__msg__YoloGraspPoseArray__Sequence * array)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (array) {
    active_vision_interfaces__msg__YoloGraspPoseArray__Sequence__fini(array);
  }
  allocator.deallocate(array, allocator.state);
}

bool
active_vision_interfaces__msg__YoloGraspPoseArray__Sequence__are_equal(const active_vision_interfaces__msg__YoloGraspPoseArray__Sequence * lhs, const active_vision_interfaces__msg__YoloGraspPoseArray__Sequence * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  if (lhs->size != rhs->size) {
    return false;
  }
  for (size_t i = 0; i < lhs->size; ++i) {
    if (!active_vision_interfaces__msg__YoloGraspPoseArray__are_equal(&(lhs->data[i]), &(rhs->data[i]))) {
      return false;
    }
  }
  return true;
}

bool
active_vision_interfaces__msg__YoloGraspPoseArray__Sequence__copy(
  const active_vision_interfaces__msg__YoloGraspPoseArray__Sequence * input,
  active_vision_interfaces__msg__YoloGraspPoseArray__Sequence * output)
{
  if (!input || !output) {
    return false;
  }
  if (output->capacity < input->size) {
    const size_t allocation_size =
      input->size * sizeof(active_vision_interfaces__msg__YoloGraspPoseArray);
    rcutils_allocator_t allocator = rcutils_get_default_allocator();
    active_vision_interfaces__msg__YoloGraspPoseArray * data =
      (active_vision_interfaces__msg__YoloGraspPoseArray *)allocator.reallocate(
      output->data, allocation_size, allocator.state);
    if (!data) {
      return false;
    }
    // If reallocation succeeded, memory may or may not have been moved
    // to fulfill the allocation request, invalidating output->data.
    output->data = data;
    for (size_t i = output->capacity; i < input->size; ++i) {
      if (!active_vision_interfaces__msg__YoloGraspPoseArray__init(&output->data[i])) {
        // If initialization of any new item fails, roll back
        // all previously initialized items. Existing items
        // in output are to be left unmodified.
        for (; i-- > output->capacity; ) {
          active_vision_interfaces__msg__YoloGraspPoseArray__fini(&output->data[i]);
        }
        return false;
      }
    }
    output->capacity = input->size;
  }
  output->size = input->size;
  for (size_t i = 0; i < input->size; ++i) {
    if (!active_vision_interfaces__msg__YoloGraspPoseArray__copy(
        &(input->data[i]), &(output->data[i])))
    {
      return false;
    }
  }
  return true;
}
