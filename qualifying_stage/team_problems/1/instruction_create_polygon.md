# Инструкция по созданию летного поля

Команда: **FlyingGOAT**  
По вопросам обращаться к: [@okonesh_dmitriy](https://t.me/okonesh_dmitriy)  
Версия: 1.0 (15.11.2023)

## Примечание
Все команды упомянутые в инструкции, могут быть запущены из любой директории, если не сказано обратное.  

## Создание мира
1. Создадим пустой файл `nto_flying_goat.world` в директории `~/catkin_ws/src/clover/clover_simulation/resources/worlds`. 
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
<!-- 4. Переместим созданную папку с моделью `aruco_map_flying_goat_txt` из директории `~/.gazebo/models` в директорию `~/catkin_ws/src/clover/clover_simulation/models`   -->
## Создание фигур
1. С помощью написанного python-скрипта `create_figures.py` создадим заданные в условии фигуры в директории `./figures`. Формат файлов &mdash; `.png`, размер &mdash; `512x512 px`.
2. С помощью написанного python-скрипта `create_models.py` создадим модели по сгенерированными в прошлом пункте фигурам в директории `./models`.
3. Скопируем содержимое директории `models` в директорию `~/catkin_ws/src/clover/clover_simulation/models`  
## Размещение фигур в симуляторе
1. В файл `~/catkin_ws/src/clover/clover_simulation/resources/worlds/nto_flying_goat.world` добавить информацию о расположении моделей, выведенный в терминал с помощью скрипта `create_world.py`.  
## Источники
1. Файлы других моделей в `~/catkin_ws/src/clover/clover_simulation/models`
2. https://clover.coex.tech/ru/aruco_map.html  
3. https://clover.coex.tech/ru/simulation_usage.html  
4. https://classic.gazebosim.org/tutorials?tut=build_model&cat=build_robot  
5. https://answers.gazebosim.org/question/3062/including-multiple-copies-of-the-same-model-in-the-fileworld/  

