import math
import os
import random


def distance(a, b):
    # функция для вычисления евклидова расстояния
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


MODELS_DIR = "models"
MIN_X, MAX_X = 0.2, 3.5  # минимальные и максимальные значения координат по оси X
MIN_Y, MAX_Y = 0.2, 5.3  # минимальные и максимальные значения координат по оси Y
DISTANCE_THRESHOLD = 1.4  # минимально допустимое расстояние между фигурами

coordinates = set()
coordinates.add((0, 0))  # запретим генерацию фигур вокруг начальной точки
ind = 0
for dir in os.listdir(MODELS_DIR):
    # для каждой фигуры генерируем случайное удовлетворяющее расположение
    x, y = 0, 0
    while True:
        x, y = random.uniform(MIN_X, MAX_X), random.uniform(MIN_Y, MAX_Y)
        for pt in coordinates:
            if distance((x, y), pt) < DISTANCE_THRESHOLD:
                break
        else:
            coordinates.add((x, y))
            break

    angle = math.pi * random.random()
    print(
        """    <include>
        <name>plate_top_{}</name>
        <uri>model://{}</uri>
        <pose>{} {} 0.5 0 0 {}</pose>
    </include>""".format(
            ind, dir, x + math.cos(angle) * 0.07, y + math.sin(angle) * 0.07, angle + math.pi / 2
        )
    )
    print(
        """    <include>
        <name>car_{}</name>
        <uri>model://{}</uri>
        <pose>{} {} 0 0 0 {}</pose>
    </include>""".format(
            ind, random.choice(["blue_car", "white_car", "green_car"]), x, y, angle
        )
    )

    ind += 1
    print()
