import cv2
import numpy as np


hsv_params = {
    "yellow": {
        "h_low": 20,
        "s_low": 127,
        "v_low": 0,
        "h_high": 50,
        "s_high": 255,
        "v_high": 255,
    },
    "red_light": {
        "h_low": 160,
        "s_low": 127,
        "v_low": 0,
        "h_high": 180,
        "s_high": 255,
        "v_high": 255,
    },
    "red_dark": {
        "h_low": 0,
        "s_low": 127,
        "v_low": 0,
        "h_high": 8,
        "s_high": 255,
        "v_high": 255,
    },
    "blue": {
        "h_low": 80,
        "s_low": 127,
        "v_low": 0,
        "h_high": 140,
        "s_high": 255,
        "v_high": 255,
    },
}


def get_image(string):
    inp_img = np.frombuffer(bytes([int(i, 16) for i in string.split()]), np.uint8)
    img = cv2.imdecode(inp_img, cv2.IMREAD_COLOR)
    return img


def solution(img, H=128, W=128, contour_filter_coeff=0.01, contour_approx_coeff=0.04):
    img = cv2.resize(img, (W, H))
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    contours_colors = {}
    threshes_colors = {}
    for color in hsv_params:
        img_thresh = cv2.inRange(
            hsv,
            (hsv_params[color]["h_low"], hsv_params[color]["s_low"], hsv_params[color]["v_low"]),
            (hsv_params[color]["h_high"], hsv_params[color]["s_high"], hsv_params[color]["v_high"]),
        )
        threshes_colors[color] = img_thresh
        contours, _ = cv2.findContours(img_thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

        contours = list(filter(lambda x: cv2.contourArea(x) >= contour_filter_coeff * H * W, contours))
        contours.sort(key=cv2.contourArea, reverse=True)
        contours_colors[color] = contours

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    black_background = False
    _, threshold = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
    if threshold[0][0] == 255:
        black_background = True
        _, threshold = cv2.threshold(gray, 110, 255, cv2.THRESH_BINARY)
        # threshold = cv2.bitwise_not(threshold)

    # cv2.imshow("img", img)
    # cv2.imshow("gray", gray)
    # cv2.imshow("thresh", threshold)
    # cv2.waitKey(0)

    contours, _ = cv2.findContours(threshold, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = list(filter(lambda x: cv2.contourArea(x) >= contour_filter_coeff * H * W, contours))
    contours.sort(key=cv2.contourArea, reverse=True)
    contour = contours[0]
    approx = cv2.approxPolyDP(contour, contour_approx_coeff * cv2.arcLength(contour, True), True)

    # cv2.drawContours(img, [contour], 0, (0, 255, 0), 3)

    M = cv2.moments(contour)
    if M["m00"] != 0:
        x = int(M["m10"] / M["m00"])
        y = int(M["m01"] / M["m00"])

    shape = 0  # triangle = 0, quadrilateral = 1, circle = 2
    if len(approx) == 3:
        shape = 0
        # cv2.putText(img, "Triangle", (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    elif len(approx) == 4:
        shape = 1
        # cv2.putText(img, "Quadrilateral", (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    else:
        shape = 2
        # cv2.putText(img, "Circle", (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

    # cv2.circle(img, (x, y), 4, (0, 255, 0), -1)
    # cv2.imshow("img", img)
    # cv2.waitKey(0)
    # cv2.destroyAllWindows()

    if contours_colors["yellow"] and shape == 1:
        return "Главная дорога"
    elif contours_colors["red_dark"] and contours_colors["blue"] and shape == 2:
        return "Стоянка запрещена"
    elif contours_colors["blue"] and shape == 1:
        return "Пешеходный переход"
    elif contours_colors["blue"] and shape == 2:
        return "Велосипедная дорожка"
    elif contours_colors["red_light"] and shape == 0:
        return "Дорожные работы"
    elif contours_colors["red_dark"] and shape == 0:
        if black_background:
            if threshold[int(y * 0.8)][x] == 0:
                return "Железнодорожный переезд без шлагбаума"
            elif threshold[int(y * 1.2)][x] == 0:
                return "Крутой подъем"
            elif threshold[int(y * 1.2)][x] == 255:
                return "Дети"
        elif not black_background:
            if threshold[int(y * 0.8)][x] == 255:
                return "Железнодорожный переезд без шлагбаума"
            elif threshold[int(y * 1.2)][x] == 255:
                return "Крутой подъем"
            elif threshold[int(y * 1.2)][x] == 0:
                return "Дети"
    elif contours_colors["red_dark"] and shape == 2:
        if threshes_colors["red_dark"][y][x] == 255:
            return "Подача звукового сигнала запрещена"
        return "Ограничение максимальной скорости"

    return "Знак неизвестен"


def main():
    img = get_image(input())
    print(solution(img))


if __name__ == "__main__":
    main()
