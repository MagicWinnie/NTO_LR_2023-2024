from typing import Dict

import cv2
import numpy as np
import pytesseract
# import easyocr


# reader = easyocr.Reader(['en'])

camera_file = {
    "camera_matrix": {"data": [166.23942373, 0, 162.19011247, 0, 166.5880924, 109.82227736, 0, 0, 1]},
    "distortion_coefficients": {
        "data": [
            2.15356885e-01,
            -1.17472846e-01,
            -3.06197672e-04,
            -1.09444025e-04,
            -4.53657258e-03,
            5.73090623e-01,
            -1.27574577e-01,
            -2.86125589e-02,
            0.00000000e00,
            0.00000000e00,
            0.00000000e00,
            0.00000000e00,
            0.00000000e00,
            0.00000000e00,
        ]
    },
}


def get_undistorted_image(cv2_image):
    mtx = camera_file["camera_matrix"]["data"]
    matrix = np.array([[mtx[0], mtx[1], mtx[2]], [mtx[3], mtx[4], mtx[5]], [mtx[6], mtx[7], mtx[8]]])
    distortions = np.array(camera_file["distortion_coefficients"]["data"])
    h, w = cv2_image.shape[:2]
    # Получение исправленной матрицы
    newcameramtx, roi = cv2.getOptimalNewCameraMatrix(matrix, distortions, (w, h), 1, (w, h))
    dst = cv2.undistort(cv2_image, matrix, distortions, None, newcameramtx)  # Исправление изображение
    x, y, w, h = roi
    dst = dst[y: y + h, x: x + w]
    height_or, width_or, depth_or = cv2_image.shape
    height_un, width_un, depth_un = dst.shape
    # Возвращение к исходному размеру
    frame = cv2.resize(dst, (0, 0), fx=(width_or / width_un), fy=(height_or / height_un))
    return frame


def adjust_contrast_brightness(img, contrast: float = 1.0, brightness: int = 0):
    """
    Adjusts contrast and brightness of an uint8 image.
    contrast:   (0.0,  inf) with 1.0 leaving the contrast as is
    brightness: [-255, 255] with 0 leaving the brightness as is
    """
    brightness += int(round(255 * (1 - contrast) / 2))
    return cv2.addWeighted(img, contrast, img, 0, brightness)


def rotate_image(mat, angle):
    """
    Rotates an image (angle in degrees) and expands image to avoid cropping
    """

    height, width = mat.shape[:2]  # image shape has 3 dimensions
    image_center = (
        width / 2,
        height / 2,
    )  # getRotationMatrix2D needs coordinates in reverse order (width, height) compared to shape

    rotation_mat = cv2.getRotationMatrix2D(image_center, angle, 1.0)

    # rotation calculates the cos and sin, taking absolutes of those.
    abs_cos = abs(rotation_mat[0, 0])
    abs_sin = abs(rotation_mat[0, 1])

    # find the new width and height bounds
    bound_w = int(height * abs_sin + width * abs_cos)
    bound_h = int(height * abs_cos + width * abs_sin)

    # subtract old image center (bringing image back to origo) and adding the new image center coordinates
    rotation_mat[0, 2] += bound_w / 2 - image_center[0]
    rotation_mat[1, 2] += bound_h / 2 - image_center[1]

    # rotate image with the new bounds and translated rotation matrix
    rotated_mat = cv2.warpAffine(mat, rotation_mat, (bound_w, bound_h), borderValue=(255, 255, 255))
    return rotated_mat


letters_to_map = "ABCEHKMOPTXY"
mapped_letters = "480548409787"

digits_to_map = "0123456789"
mapped_digits = "OTXEAEOTBP"

map_letters_to_digits = dict([(letters_to_map[i], mapped_letters[i]) for i in range(len(letters_to_map))])
map_digits_to_letters = dict([(digits_to_map[i], mapped_digits[i]) for i in range(len(digits_to_map))])


def correct_number(number: str) -> str:
    output = ""
    output += map_digits_to_letters.get(number[0], number[0])
    output += map_letters_to_digits.get(number[1], number[1])
    output += map_letters_to_digits.get(number[2], number[2])
    output += map_letters_to_digits.get(number[3], number[3])
    output += map_digits_to_letters.get(number[4], number[4])
    output += map_digits_to_letters.get(number[5], number[5])
    return output


# cap = cv2.VideoCapture("/home/dmitriy/2024-03-26 13-50-33.mp4")
# cap = cv2.VideoCapture("/home/dmitriy/Videos/nto_day1_lr.mp4")
cap = cv2.VideoCapture("/home/dmitriy/2024-03-27 13-21-58.mp4")

percent = 0.4

counter = 0
numbers = set()

plates_count = dict()

do_recognition = True
while cap.isOpened():
    ret, image = cap.read()

    if not ret:
        break

    # image = get_undistorted_image(image)

    image_to_publish = image.copy()
    image_text_rec = image.copy()
    image = adjust_contrast_brightness(image, contrast=3)

    if do_recognition:
        min_y, max_y = int(percent * image.shape[0]), int((1 - percent) * image.shape[0])
        min_x, max_x = int(0.7 * percent * image.shape[1]), int((1 - 0.7 * percent) * image.shape[1])
        cv2.line(image_to_publish, (min_x, min_y), (min_x, max_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (min_x, max_y), (max_x, max_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (max_x, max_y), (max_x, min_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (max_x, min_y), (min_x, min_y), (190, 190, 190), 2)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        # gray = gray[min_y: max_y, min_x: max_x]
        # image_to_publish = image_to_publish[min_y:max_y, min_x: max_x]

        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
        thresh = cv2.erode(thresh, np.ones((8, 8), dtype=np.uint8))
        thresh = cv2.dilate(thresh, np.ones((7, 7), dtype=np.uint8))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, np.ones((11, 11), dtype=np.uint8))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, np.ones((5, 5), dtype=np.uint8))
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2:]
        for contour in contours:
            bx, by, bw, bh = cv2.boundingRect(contour)
            center_x = bx + bw / 2
            center_y = by + bh / 2
            if center_x < min_x or center_x > max_x or center_y < min_y or center_y > max_y:
                continue
            cv2.circle(image_to_publish, (int(center_x), int(center_y)), 3, (0, 255, 0), -1)

            aspect = bw / bh
            eps = abs(1 - aspect)
            if eps < 0.3:
                continue

            area = cv2.contourArea(contour)
            if area < 5000 or area > 13000:
                continue

            rect = cv2.minAreaRect(contour)
            box = cv2.boxPoints(rect)
            box = np.intp(box)
            width = int(rect[1][0])
            height = int(rect[1][1])
            
            src_pts = box.astype("float32")
            dst_pts = np.array([[0, height - 1],
                                [0, 0],
                                [width - 1, 0],
                                [width - 1, height - 1]], dtype="float32")
            M = cv2.getPerspectiveTransform(src_pts, dst_pts)
            cropped = cv2.warpPerspective(image_text_rec, M, (width, height))
            if cropped.shape[1] > cropped.shape[0]:
                cropped = rotate_image(cropped, 90)

            cropped_gray = cv2.cvtColor(cropped, cv2.COLOR_BGR2GRAY)
            cropped_thresh = cv2.adaptiveThreshold(
                cropped_gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 5, 14
            )
            cropped_thresh = cv2.erode(cropped_thresh, np.ones((2, 2), dtype=np.uint8))

            cv2.imshow("cropped", cropped_thresh)
            # result = reader.readtext(cropped_thresh)
            plate_number1: Dict = pytesseract.image_to_data(
                cropped_thresh,
                lang="eng",
                config="--oem 0 --psm 11 -c tessedit_char_whitelist=ABEKMHOPCTYX0123456789",
                output_type="dict"
            )
            cropped_thresh = rotate_image(cropped_thresh, 180)
            # result += reader.readtext(cropped_thresh)
            # print(max(result, key=lambda x: x[-1])[-2])
            plate_number2: Dict = pytesseract.image_to_data(
                cropped_thresh,
                lang="eng",
                config="--oem 0 --psm 11 -c tessedit_char_whitelist=ABEKMHOPCTYX0123456789",
                output_type="dict"
            )
            confs = plate_number1["conf"] + plate_number2["conf"]
            texts = plate_number1["text"] + plate_number2["text"]
            confs_texts = [(conf, text) for conf, text in zip(confs, texts) if conf != -1 and len(text.strip()) == 6]
            if confs_texts:
                confs_texts.sort(key=lambda pair: pair[0])
                confs, texts = zip(*confs_texts)

                conf = confs[0]
                text = texts[0].strip()
                print(correct_number(text), conf)

        cv2.imshow("image_to_publish", image_to_publish)
        cv2.imshow("thresh", thresh)
        if cv2.waitKey(15) == 27:
            break

    counter += 1

cv2.destroyAllWindows()

print(numbers)
print()
print(plates_count)
for i, num in enumerate(sorted(plates_count, key=plates_count.get, reverse=True)):
    print(f"Car {i + 1}: {num}")
    if i == 15:
        break
