// generated from rosidl_generator_cpp/resource/idl__struct.hpp.em
// with input from active_vision_interfaces:msg/YoloGraspPose.idl
// generated code does not contain a copyright notice

#ifndef ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__STRUCT_HPP_
#define ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__STRUCT_HPP_

#include <algorithm>
#include <array>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "rosidl_runtime_cpp/bounded_vector.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


// Include directives for member types
// Member 'header'
#include "std_msgs/msg/detail/header__struct.hpp"
// Member 'pose'
#include "geometry_msgs/msg/detail/pose__struct.hpp"

#ifndef _WIN32
# define DEPRECATED__active_vision_interfaces__msg__YoloGraspPose __attribute__((deprecated))
#else
# define DEPRECATED__active_vision_interfaces__msg__YoloGraspPose __declspec(deprecated)
#endif

namespace active_vision_interfaces
{

namespace msg
{

// message struct
template<class ContainerAllocator>
struct YoloGraspPose_
{
  using Type = YoloGraspPose_<ContainerAllocator>;

  explicit YoloGraspPose_(rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  : header(_init),
    pose(_init)
  {
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->object_id = 0l;
      this->object_name = "";
      this->object_type = "";
      this->confidence = 0.0;
    }
  }

  explicit YoloGraspPose_(const ContainerAllocator & _alloc, rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  : object_name(_alloc),
    object_type(_alloc),
    header(_alloc, _init),
    pose(_alloc, _init)
  {
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->object_id = 0l;
      this->object_name = "";
      this->object_type = "";
      this->confidence = 0.0;
    }
  }

  // field types and members
  using _object_id_type =
    int32_t;
  _object_id_type object_id;
  using _object_name_type =
    std::basic_string<char, std::char_traits<char>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<char>>;
  _object_name_type object_name;
  using _object_type_type =
    std::basic_string<char, std::char_traits<char>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<char>>;
  _object_type_type object_type;
  using _header_type =
    std_msgs::msg::Header_<ContainerAllocator>;
  _header_type header;
  using _pose_type =
    geometry_msgs::msg::Pose_<ContainerAllocator>;
  _pose_type pose;
  using _confidence_type =
    double;
  _confidence_type confidence;

  // setters for named parameter idiom
  Type & set__object_id(
    const int32_t & _arg)
  {
    this->object_id = _arg;
    return *this;
  }
  Type & set__object_name(
    const std::basic_string<char, std::char_traits<char>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<char>> & _arg)
  {
    this->object_name = _arg;
    return *this;
  }
  Type & set__object_type(
    const std::basic_string<char, std::char_traits<char>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<char>> & _arg)
  {
    this->object_type = _arg;
    return *this;
  }
  Type & set__header(
    const std_msgs::msg::Header_<ContainerAllocator> & _arg)
  {
    this->header = _arg;
    return *this;
  }
  Type & set__pose(
    const geometry_msgs::msg::Pose_<ContainerAllocator> & _arg)
  {
    this->pose = _arg;
    return *this;
  }
  Type & set__confidence(
    const double & _arg)
  {
    this->confidence = _arg;
    return *this;
  }

  // constant declarations

  // pointer types
  using RawPtr =
    active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator> *;
  using ConstRawPtr =
    const active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator> *;
  using SharedPtr =
    std::shared_ptr<active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator>>;
  using ConstSharedPtr =
    std::shared_ptr<active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator> const>;

  template<typename Deleter = std::default_delete<
      active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator>>>
  using UniquePtrWithDeleter =
    std::unique_ptr<active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator>, Deleter>;

  using UniquePtr = UniquePtrWithDeleter<>;

  template<typename Deleter = std::default_delete<
      active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator>>>
  using ConstUniquePtrWithDeleter =
    std::unique_ptr<active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator> const, Deleter>;
  using ConstUniquePtr = ConstUniquePtrWithDeleter<>;

  using WeakPtr =
    std::weak_ptr<active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator>>;
  using ConstWeakPtr =
    std::weak_ptr<active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator> const>;

  // pointer types similar to ROS 1, use SharedPtr / ConstSharedPtr instead
  // NOTE: Can't use 'using' here because GNU C++ can't parse attributes properly
  typedef DEPRECATED__active_vision_interfaces__msg__YoloGraspPose
    std::shared_ptr<active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator>>
    Ptr;
  typedef DEPRECATED__active_vision_interfaces__msg__YoloGraspPose
    std::shared_ptr<active_vision_interfaces::msg::YoloGraspPose_<ContainerAllocator> const>
    ConstPtr;

  // comparison operators
  bool operator==(const YoloGraspPose_ & other) const
  {
    if (this->object_id != other.object_id) {
      return false;
    }
    if (this->object_name != other.object_name) {
      return false;
    }
    if (this->object_type != other.object_type) {
      return false;
    }
    if (this->header != other.header) {
      return false;
    }
    if (this->pose != other.pose) {
      return false;
    }
    if (this->confidence != other.confidence) {
      return false;
    }
    return true;
  }
  bool operator!=(const YoloGraspPose_ & other) const
  {
    return !this->operator==(other);
  }
};  // struct YoloGraspPose_

// alias to use template instance with default allocator
using YoloGraspPose =
  active_vision_interfaces::msg::YoloGraspPose_<std::allocator<void>>;

// constant definitions

}  // namespace msg

}  // namespace active_vision_interfaces

#endif  // ACTIVE_VISION_INTERFACES__MSG__DETAIL__YOLO_GRASP_POSE__STRUCT_HPP_
