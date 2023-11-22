"""
Скрипт для копирования файлов, необходимых для установки мира, из среды catkin_ws 
"""
import os
import shutil
from distutils.dir_util import copy_tree

HOME = "/home/dmitriy/clover_ros/"

files = [
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover/launch/clover.launch",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover/launch/aruco.launch",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/aruco_pose/map/map_flying_goat.txt",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/launch/simulator.launch",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/resources/worlds/nto_flying_goat.world",
]
directories = [
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/aruco_map_flying_goat_txt/",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/circle_white/",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/circle_yellow/",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/hexagon_blue/",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/pentagon_green/",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/pentagon_red/",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/rhombus_blue/",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/rhombus_yellow/",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/square_green/",
    "/home/dmitriy/clover_ros/catkin_ws/src/clover/clover_simulation/models/square_red/",
]

for src in files + directories:
    src_without_home = src.replace(HOME, "")
    dst = os.path.dirname(src_without_home)
    if not os.path.exists(dst):
        os.makedirs(dst)
    if os.path.isfile(src):
        shutil.copy(src, dst)
    else:
        copy_tree(src, dst)
