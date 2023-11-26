# Инструкция по установке мира и конфигурационных файлов на другой компьютер

Команда: **FlyingGOAT**  
По вопросам обращаться к: [@okonesh_dmitriy](https://t.me/okonesh_dmitriy)  

# Инструкция
1. Скопируйте папку `catkin_ws` из архива с заменой файлов в директорию, содержащую `catkin_ws` на вашей системе (`/home/clover` на виртуальной машине):
```shell
cp -a ./catkin_ws/. $(dirname $(dirname $(dirname $(catkin_find clover | grep "/src/clover"))))
```