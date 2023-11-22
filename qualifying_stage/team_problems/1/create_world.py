import os
import random


def distance(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


MODELS_DIR = "models"
MIN_X, MAX_X = 0.2, 3.5
MIN_Y, MAX_Y = 0.2, 5.3
DISTANCE_THRESHOLD = 0.9

coordinates = set()
coordinates.add((0, 0))
for dir in os.listdir(MODELS_DIR):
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
        <name>{}</name>
        <pose>{} {} 0 0 0 0</pose>
    </include>""".format(
            dir, dir.replace("_", " ").title(), round(x, 3), round(y, 3)
        )
    )

    print()
