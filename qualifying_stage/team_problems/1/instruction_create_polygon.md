# Инструкция по созданию летного поля

Команда: **FlyingGOAT**  
По вопросам обращаться к: [@okonesh_dmitriy](https://t.me/okonesh_dmitriy)  
Версия: 1.0 (22.11.2023)

## Создание мира
1. Создадим пустой файл `nto_flying_goat.world` в директории `~/catkin_ws/src/clover/clover_simulation/resources/worlds`:  
`echo "" > ~/catkin_ws/src/clover/clover_simulation/resources/worlds/nto_flying_goat.world`
2. В файле `~/catkin_ws/src/clover/clover_simulation/launch/simulator.launch` меняем значение аргумента `world_name` на `$(find clover_simulation)/resources/worlds/nto_flying_goat.world`:
    ```xml
    <arg name="world_name" value="$(find clover_simulation)/resources/worlds/nto_flying_goat.world"/>
    ```
## Настройка aruco
### Включение работы с aruco  
1. В файле `~/catkin_ws/src/clover/clover/launch/clover.launch` выставляем значение аргумента `aruco` на `true`:
    ```xml
    <arg name="aruco" default="true"/>
    ```
2. В файле `~/catkin_ws/src/clover/clover/launch/aruco.launch` выставляем значения аргументов `aruco_map`, `aruco_detect` и `aruco_vpe` на `true`:
    ```xml
    <arg name="aruco_detect" default="true"/>
    <arg name="aruco_map" default="true"/>
    <arg name="aruco_vpe" default="true"/>
    ```
### Генерация карты маркеров
1. Выполняем следующую команду для генерации поля маркеров с заданными в условии параметрами:
    ```shell
    rosrun aruco_pose genmap.py 0.3 5 7 0.9 0.9 0 --bottom-left -o map_flying_goat.txt
    ```
2. В файле `~/catkin_ws/src/clover/clover/launch/aruco.launch` выставляем значение аргумента `map` на `map_flying_goat.txt`:
    ```xml
    <arg name="map" default="map_flying_goat.txt"/>
    ```
3. Выполняем следующую команду для создания нового мира с ранее сгенерированной картой маркеров:
    ```shell
    rosrun clover_simulation aruco_gen --single-model --source-world=$(catkin_find clover_simulation resources/worlds/clover.world) $(catkin_find aruco_pose map/map_flying_goat.txt) > $(catkin_find clover_simulation resources/worlds/nto_flying_goat.world)
    ```
4. Переместим созданную папку с моделью `aruco_map_flying_goat_txt` из директории `~/.gazebo/models` в директорию `~/catkin_ws/src/clover/clover_simulation/models`:  
`mv ~/.gazebo/models/aruco_map_flying_goat_txt ~/catkin_ws/src/clover/clover_simulation/models`
## Создание фигур
1. Запустим python-скрипт `create_figures.py`, чтобы сгенерировать текстуры фигур по условию. С помощью библиотеки OpenCV, скрипт создает `.png` текстуры размером `512x512 px` в директории `./figures`. Эта директория является временной и не нужно куда-то ее копировать.
2. Запустим python-скрипт `create_models.py`, чтобы создать gazebo-модели по сгенерированным в прошлом пункте текстурам и информации из условия. Директория `./models` хранит gazebo-модели.
3. Скопируем содержимое директории `models` в директорию `~/catkin_ws/src/clover/clover_simulation/models`:  
`cp -a ./models/. ~/catkin_ws/src/clover/clover_simulation/models`
## Размещение фигур в симуляторе
1. Запустим python-скрипт `create_world.py`, чтобы сгенерировать информацию о расположении моделей в мире. Информация будет выведена в терминал.  
2. Скопируем выведенную информацию в файл `~/catkin_ws/src/clover/clover_simulation/resources/worlds/nto_flying_goat.world` после модели `model://parquet_plane`.  
## Источники
1. Файлы других моделей в `~/catkin_ws/src/clover/clover_simulation/models`
2. <https://clover.coex.tech/ru/aruco_map.html>  
3. <https://clover.coex.tech/ru/simulation_usage.html>  
4. <https://classic.gazebosim.org/tutorials?tut=build_model&cat=build_robot>  
5. <https://answers.gazebosim.org/question/3062/including-multiple-copies-of-the-same-model-in-the-fileworld/>  

