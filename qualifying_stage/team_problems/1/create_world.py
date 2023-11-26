import os
import random


def distance(a, b):
    # функция для вычисления евклидова расстояния
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


MODELS_DIR = "models"
MIN_X, MAX_X = 0.2, 3.5  # минимальные и максимальные значения координат по оси X
MIN_Y, MAX_Y = 0.2, 5.3  # минимальные и максимальные значения координат по оси Y
DISTANCE_THRESHOLD = 0.9  # минимально допустимое расстояние между фигурами

coordinates = set()
coordinates.add((0, 0))  # запретим генерацию фигур вокруг начальной точки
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

    print(
        """    <include>
        <uri>model://{}</uri>
        <pose>{} {} 0 0 0 0</pose>
    </include>""".format(
            dir, round(x, 3), round(y, 3)
        )
    )
    print()
