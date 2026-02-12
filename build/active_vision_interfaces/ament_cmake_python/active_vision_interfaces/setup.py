from setuptools import find_packages
from setuptools import setup

setup(
    name='active_vision_interfaces',
    version='0.0.0',
    packages=find_packages(
        include=('active_vision_interfaces', 'active_vision_interfaces.*')),
)
