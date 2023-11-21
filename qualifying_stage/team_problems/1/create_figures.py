# -*- coding: utf-8 -*-
"""
Создает .png файлы заданных фигур в директории `FIGURES_DIR`
"""
import os
import math
import cv2
import numpy as np

FIGURES_DIR = "figures"
H, W = 512, 512
INF = 100000

# создаем директорию для записи файлов, если не существует
os.makedirs(FIGURES_DIR, exist_ok=True)


def polygon(sides, radius, rotation=0):
    # Создает массив точек для правильного многоугольника
    # https://stackoverflow.com/a/23414895
    one_segment = math.pi * 2 / sides

    points = [
        (
            int(math.sin(one_segment * i + rotation) * radius),
            int(math.cos(one_segment * i + rotation) * radius),
        )
        for i in range(sides)
    ]

    return points


# Заданные фигуры в условии
# (можем аппроксимировать круг как многоугольник с большим количеством сторон
# для упрощения кода)
figures = (
    (polygon(5, min(W // 2, H // 2), math.pi), (0, 255, 0, 255), "pentagon_green"),
    (polygon(5, min(W // 2, H // 2), math.pi), (0, 0, 255, 255), "pentagon_red"),
    (polygon(INF, min(W // 2, H // 2), math.pi), (0, 255, 255, 255), "circle_yellow"),
    (polygon(INF, min(W // 2, H // 2), math.pi), (255, 255, 255, 255), "circle_white"),
    (polygon(4, min(W // 2, H // 2), math.pi / 2), (0, 255, 255, 255), "rhombus_yellow"),
    (polygon(4, min(W // 2, H // 2), math.pi / 2), (255, 0, 0, 255), "rhombus_blue"),
    (polygon(4, min(W // 2, H // 2), math.pi / 4), (0, 0, 255, 255), "square_red"),
    (polygon(4, min(W // 2, H // 2), math.pi / 4), (0, 255, 0, 255), "square_green"),
    (polygon(6, min(W // 2, H // 2), math.pi), (255, 0, 0, 255), "hexagon_blue"),
)

for pts, color, name in figures:
    # Создаем пустое прозрачное изображение
    image = np.zeros((H, W, 4), dtype=np.uint8)

    # Сдвигаем координаты, чтобы фигура встала посередине изображения
    min_x, min_y = abs(min([pt[0] for pt in pts])), abs(min([pt[1] for pt in pts]))
    pts = list(map(lambda pt: (pt[0] + min_x, pt[1] + min_y), pts))
    max_x, max_y = max([pt[0] for pt in pts]), max([pt[1] for pt in pts])
    pts = list(map(lambda pt: (pt[0] + (W - max_x) // 2, pt[1] + (H - max_y) // 2), pts))

    # Нарисовать точки
    cv2.fillPoly(image, [np.array(pts, dtype=np.int64)], color)

    # Убрать пустые пиксели с границ
    y_nonzero, x_nonzero, _ = np.nonzero(image)
    if np.max(y_nonzero) - np.min(y_nonzero) > np.max(x_nonzero) - np.min(x_nonzero):
        image = image[np.min(y_nonzero) : np.max(y_nonzero), np.min(y_nonzero) : np.max(y_nonzero)]
    else:
        image = image[np.min(x_nonzero) : np.max(x_nonzero), np.min(x_nonzero) : np.max(x_nonzero)]
    # Сделать все изображения одного размера
    image = cv2.resize(image, (H, W))

    # Записать изображения для текстуры
    cv2.imwrite(os.path.join(FIGURES_DIR, name + ".png"), image)
    # cv2.imshow("image", image)
    # cv2.waitKey(0)
