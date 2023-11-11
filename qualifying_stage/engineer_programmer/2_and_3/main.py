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
        "h_low": 145,
        "s_low": 216,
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
    "black": {
        "h_low": 0,
        "s_low": 0,
        "v_low": 0,
        "h_high": 60,
        "s_high": 60,
        "v_high": 145,
    },
}


def get_image(string):
    inp_img = np.frombuffer(bytes([int(i, 16) for i in string.split()]), np.uint8)
    img = cv2.imdecode(inp_img, cv2.IMREAD_COLOR)
    return img


def crop_sign(img, H, W, thresh_low_black_bg, thresh_low_white_bg):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, threshold = cv2.threshold(gray, thresh_low_black_bg, 255, cv2.THRESH_BINARY_INV)
    black_bg = False
    if threshold[0][0] == 255:
        black_bg = True
        _, threshold = cv2.threshold(gray, thresh_low_white_bg, 255, cv2.THRESH_BINARY)

    y_nonzero, x_nonzero = np.nonzero(threshold)
    threshold = threshold[np.min(y_nonzero) : np.max(y_nonzero), np.min(x_nonzero) : np.max(x_nonzero)]
    img = img[np.min(y_nonzero) : np.max(y_nonzero), np.min(x_nonzero) : np.max(x_nonzero)]

    img = cv2.copyMakeBorder(img, 32, 32, 32, 32, cv2.BORDER_CONSTANT, None, img[0][0].tolist())
    threshold = cv2.copyMakeBorder(threshold, 32, 32, 32, 32, cv2.BORDER_CONSTANT, None, 0)

    threshold_shape = np.copy(threshold)
    mask_floodfill = np.zeros((threshold_shape.shape[0] + 2, threshold_shape.shape[1] + 2), dtype=np.uint8)
    cv2.floodFill(threshold_shape, mask_floodfill, (0, 0), 255, 0, 0, 4 | (255 << 8) | cv2.FLOODFILL_MASK_ONLY)
    mask_floodfill = cv2.bitwise_not(mask_floodfill)
    threshold_shape = threshold_shape | mask_floodfill[1 : mask_floodfill.shape[0] - 1, 1 : mask_floodfill.shape[1] - 1]
    threshold_shape = threshold_shape[8 : threshold_shape.shape[0] - 8, 8 : threshold_shape.shape[1] - 8]
    threshold_shape = cv2.medianBlur(threshold_shape, 5)
    # img[threshold_shape == 0] = (255, 255, 255)

    # cv2.imshow("threshold_shape", mask_floodfill)

    img = cv2.resize(img, (W, H))
    threshold = cv2.resize(threshold, (W, H))
    threshold_shape = cv2.resize(threshold_shape, (W, H))

    return img, threshold_shape, threshold, black_bg


def solution(
    img,
    H=256,
    W=256,
    contour_filter_coeff=0.0025,
    contour_approx_coeff=0.02,
    thresh_low_black_bg=230,
    thresh_low_white_bg=90,
):
    img, threshold_shape, threshold, black_bg = crop_sign(img, H, W, thresh_low_black_bg, thresh_low_white_bg)
    # gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # print(black_bg)
    # cv2.imshow("img", img)
    # cv2.imshow("threshold", threshold)
    # cv2.waitKey(0)

    contours, _ = cv2.findContours(threshold_shape, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = list(filter(lambda x: cv2.contourArea(x) >= contour_filter_coeff * H * W, contours))
    contours.sort(key=cv2.contourArea, reverse=True)
    contour = contours[0]
    approx = cv2.approxPolyDP(contour, contour_approx_coeff * cv2.arcLength(contour, True), True)

    shape_mask = np.zeros(threshold.shape, dtype=np.uint8)
    cv2.drawContours(shape_mask, [contour], 0, 255, -1)
    # cv2.imshow("shape", shape_mask)

    cv2.drawContours(img, [contour], 0, (0, 255, 0), 2)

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

    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    contours_colors = {}
    threshes_colors = {}
    for color in hsv_params:
        img_thresh = cv2.inRange(
            hsv,
            (hsv_params[color]["h_low"], hsv_params[color]["s_low"], hsv_params[color]["v_low"]),
            (hsv_params[color]["h_high"], hsv_params[color]["s_high"], hsv_params[color]["v_high"]),
        )
        img_thresh = cv2.bitwise_and(shape_mask, img_thresh)
        # cv2.imshow(color, img_thresh)
        threshes_colors[color] = img_thresh
        contours_color, _ = cv2.findContours(img_thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

        contours_color = list(filter(lambda x: cv2.contourArea(x) >= contour_filter_coeff * H * W, contours_color))
        contours_color.sort(key=cv2.contourArea, reverse=True)
        if contours_color:
            contours_colors[color] = contours_color[0]

    # print(contours_colors.keys())
    print(shape)
    # cv2.circle(img, (x, y), 4, (0, 255, 0), -1)
    cv2.imshow("img", img)
    cv2.waitKey(0)
    # cv2.destroyAllWindows()

    if "yellow" in contours_colors and shape == 1:
        return "Главная дорога"
    elif "red_dark" in contours_colors and "blue" in contours_colors and shape == 2:
        return "Стоянка запрещена"
    elif "blue" in contours_colors and "black" in contours_colors and shape == 1:
        return "Пешеходный переход"
    elif "blue" in contours_colors and shape == 2:
        return "Велосипедная дорожка"
    elif "red_light" in contours_colors and "black" in contours_colors and shape == 0:
        return "Дорожные работы"
    elif "red_dark" in contours_colors and "black" in contours_colors and shape == 0:
        if threshold[int(y * 0.8)][x] == (0 if black_bg else 255):
            return "Железнодорожный переезд без шлагбаума"
        elif threshold[int(y * 1.2)][x] == (0 if black_bg else 255):
            return "Крутой подъем"
        elif threshold[int(y * 1.2)][x] != (0 if black_bg else 255):
            return "Дети"
    elif "red_dark" in contours_colors and "black" in contours_colors:
        if threshes_colors["red_dark"][y][x] == 255:
            return "Подача звукового сигнала запрещена"
        return "Ограничение максимальной скорости"

    return "Знак неизвестен"


def main():
    img = get_image(input())
    print(solution(img))


if __name__ == "__main__":
    main()
