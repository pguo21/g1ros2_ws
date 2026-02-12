// generated from rosidl_generator_c/resource/idl__functions.h.em
// with input from active_vision_interfaces:msg/YoloGraspPose.idl
// generated code does not contain a copyright notice

#ifndef ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__FUNCTIONS_H_
#define ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__FUNCTIONS_H_

#ifdef __cplusplus
extern "C"
{
#endif

#include <stdbool.h>
#include <stdlib.h>

#include "rosidl_runtime_c/visibility_control.h"
#include "active_vision_interfaces/msg/rosidl_generator_c__visibility_control.h"

#include "active_vision_interfaces/msg/detail/yolo_grasp_pose__struct.h"

/// Initialize msg/YoloGraspPose message.
/**
 * If the init function is called twice for the same message without
 * calling fini inbetween previously allocated memory will be leaked.
 * \param[in,out] msg The previously allocated message pointer.
 * Fields without a default value will not be initialized by this function.
 * You might want to call memset(msg, 0, sizeof(
 * active_vision_interfaces__msg__YoloGraspPose
 * )) before or use
 * active_vision_interfaces__msg__YoloGraspPose__create()
 * to allocate and initialize the message.
 * \return true if initialization was successful, otherwise false
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
bool
active_vision_interfaces__msg__YoloGraspPose__init(active_vision_interfaces__msg__YoloGraspPose * msg);

/// Finalize msg/YoloGraspPose message.
/**
 * \param[in,out] msg The allocated message pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
void
active_vision_interfaces__msg__YoloGraspPose__fini(active_vision_interfaces__msg__YoloGraspPose * msg);

/// Create msg/YoloGraspPose message.
/**
 * It allocates the memory for the message, sets the memory to zero, and
 * calls
 * active_vision_interfaces__msg__YoloGraspPose__init().
 * \return The pointer to the initialized message if successful,
 * otherwise NULL
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
active_vision_interfaces__msg__YoloGraspPose *
active_vision_interfaces__msg__YoloGraspPose__create();

/// Destroy msg/YoloGraspPose message.
/**
 * It calls
 * active_vision_interfaces__msg__YoloGraspPose__fini()
 * and frees the memory of the message.
 * \param[in,out] msg The allocated message pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
void
active_vision_interfaces__msg__YoloGraspPose__destroy(active_vision_interfaces__msg__YoloGraspPose * msg);

/// Check for msg/YoloGraspPose message equality.
/**
 * \param[in] lhs The message on the left hand size of the equality operator.
 * \param[in] rhs The message on the right hand size of the equality operator.
 * \return true if messages are equal, otherwise false.
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
bool
active_vision_interfaces__msg__YoloGraspPose__are_equal(const active_vision_interfaces__msg__YoloGraspPose * lhs, const active_vision_interfaces__msg__YoloGraspPose * rhs);

/// Copy a msg/YoloGraspPose message.
/**
 * This functions performs a deep copy, as opposed to the shallow copy that
 * plain assignment yields.
 *
 * \param[in] input The source message pointer.
 * \param[out] output The target message pointer, which must
 *   have been initialized before calling this function.
 * \return true if successful, or false if either pointer is null
 *   or memory allocation fails.
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
bool
active_vision_interfaces__msg__YoloGraspPose__copy(
  const active_vision_interfaces__msg__YoloGraspPose * input,
  active_vision_interfaces__msg__YoloGraspPose * output);

/// Initialize array of msg/YoloGraspPose messages.
/**
 * It allocates the memory for the number of elements and calls
 * active_vision_interfaces__msg__YoloGraspPose__init()
 * for each element of the array.
 * \param[in,out] array The allocated array pointer.
 * \param[in] size The size / capacity of the array.
 * \return true if initialization was successful, otherwise false
 * If the array pointer is valid and the size is zero it is guaranteed
 # to return true.
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
bool
active_vision_interfaces__msg__YoloGraspPose__Sequence__init(active_vision_interfaces__msg__YoloGraspPose__Sequence * array, size_t size);

/// Finalize array of msg/YoloGraspPose messages.
/**
 * It calls
 * active_vision_interfaces__msg__YoloGraspPose__fini()
 * for each element of the array and frees the memory for the number of
 * elements.
 * \param[in,out] array The initialized array pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
void
active_vision_interfaces__msg__YoloGraspPose__Sequence__fini(active_vision_interfaces__msg__YoloGraspPose__Sequence * array);

/// Create array of msg/YoloGraspPose messages.
/**
 * It allocates the memory for the array and calls
 * active_vision_interfaces__msg__YoloGraspPose__Sequence__init().
 * \param[in] size The size / capacity of the array.
 * \return The pointer to the initialized array if successful, otherwise NULL
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
active_vision_interfaces__msg__YoloGraspPose__Sequence *
active_vision_interfaces__msg__YoloGraspPose__Sequence__create(size_t size);

/// Destroy array of msg/YoloGraspPose messages.
/**
 * It calls
 * active_vision_interfaces__msg__YoloGraspPose__Sequence__fini()
 * on the array,
 * and frees the memory of the array.
 * \param[in,out] array The initialized array pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
void
active_vision_interfaces__msg__YoloGraspPose__Sequence__destroy(active_vision_interfaces__msg__YoloGraspPose__Sequence * array);

/// Check for msg/YoloGraspPose message array equality.
/**
 * \param[in] lhs The message array on the left hand size of the equality operator.
 * \param[in] rhs The message array on the right hand size of the equality operator.
 * \return true if message arrays are equal in size and content, otherwise false.
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
bool
active_vision_interfaces__msg__YoloGraspPose__Sequence__are_equal(const active_vision_interfaces__msg__YoloGraspPose__Sequence * lhs, const active_vision_interfaces__msg__YoloGraspPose__Sequence * rhs);

/// Copy an array of msg/YoloGraspPose messages.
/**
 * This functions performs a deep copy, as opposed to the shallow copy that
 * plain assignment yields.
 *
 * \param[in] input The source array pointer.
 * \param[out] output The target array pointer, which must
 *   have been initialized before calling this function.
 * \return true if successful, or false if either pointer
 *   is null or memory allocation fails.
 */
ROSIDL_GENERATOR_C_PUBLIC_active_vision_interfaces
bool
active_vision_interfaces__msg__YoloGraspPose__Sequence__copy(
  const active_vision_interfaces__msg__YoloGraspPose__Sequence * input,
  active_vision_interfaces__msg__YoloGraspPose__Sequence * output);

#ifdef __cplusplus
}
#endif

#endif  // ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__FUNCTIONS_H_
