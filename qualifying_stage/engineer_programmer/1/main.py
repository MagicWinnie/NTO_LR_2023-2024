import requests
import cv2
import numpy as np


hsv_params = {
    "Желтый": {
        "h_low": 20,
        "s_low": 127,
        "v_low": 0,
        "h_high": 50,
        "s_high": 255,
        "v_high": 255,
    },
    "Зеленый": {
        "h_low": 50,
        "s_low": 127,
        "v_low": 0,
        "h_high": 80,
        "s_high": 255,
        "v_high": 255,
    },
    "Красный": {
        "h_low": 160,
        "s_low": 127,
        "v_low": 0,
        "h_high": 180,
        "s_high": 255,
        "v_high": 255,
    },
    "Синий": {
        "h_low": 80,
        "s_low": 127,
        "v_low": 0,
        "h_high": 140,
        "s_high": 255,
        "v_high": 255,
    },
    "Фиолетовый": {
        "h_low": 140,
        "s_low": 127,
        "v_low": 0,
        "h_high": 160,
        "s_high": 255,
        "v_high": 255,
    },
}


def get_image(url):
    resp = requests.get(url, stream=True).raw
    img = np.asarray(bytearray(resp.read()), dtype="uint8")
    img = cv2.imdecode(img, cv2.IMREAD_COLOR)
    return img


def solution(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    areas = {}
    for key in hsv_params:
        img_thresh = cv2.inRange(
            hsv,
            (hsv_params[key]["h_low"], hsv_params[key]["s_low"], hsv_params[key]["v_low"]),
            (hsv_params[key]["h_high"], hsv_params[key]["s_high"], hsv_params[key]["v_high"]),
        )
        _, contours, _ = cv2.findContours(img_thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            max_contour = max(contours, key=cv2.contourArea)
            areas[key] = cv2.contourArea(max_contour)
        else:
            areas[key] = 0

    return areas


def main():
    url = input()
    img = get_image(url)
    areas = solution(img)
    for color, area in areas.items():
        print(f"{color}: {area}")


if __name__ == "__main__":
    main()
