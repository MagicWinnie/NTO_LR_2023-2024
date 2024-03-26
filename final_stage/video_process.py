import cv2
import numpy as np
import pytesseract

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


def correct_number(number):
    def digit(ch):
        # place for digit
        if ch.isdigit():
            return ch
        if ch == "B":
            return "8"
        if ch == "O":
            return "0"
        if ch == "T":
            return "1"
        if ch == "A":
            return "4"
        return ch

    def letter(ch):
        # place for letter
        if ch.isalpha():
            return ch
        if ch == "8":
            return "B"
        if ch == "0":
            return "O"
        if ch == "1":
            return "T"
        if ch == "4":
            return "A"
        return ch

    output = ""
    output += letter(number[0])
    output += digit(number[1])
    output += digit(number[2])
    output += digit(number[3])
    output += letter(number[4])
    output += letter(number[5])
    return output


# cap = cv2.VideoCapture("/home/dmitriy/2024-03-26 13-50-33.mp4")
cap = cv2.VideoCapture("/home/dmitriy/Videos/nto_day1_lr.mp4")
# cap = cv2.VideoCapture("/home/dmitriy/Videos/nto_day2_lr.mp4")

percent = 0.08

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

    if counter % 2 == 0:
        min_y, max_y = int(percent * image.shape[0]), int((1 - percent) * image.shape[0])
        min_x, max_x = int(1.5 * percent * image.shape[1]), int((1 - 1.5 * percent) * image.shape[1])
        cv2.line(image_to_publish, (min_x, min_y), (min_x, max_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (min_x, max_y), (max_x, max_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (max_x, max_y), (max_x, min_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (max_x, min_y), (min_x, min_y), (190, 190, 190), 2)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        # gray = gray[min_y: max_y, min_x: max_x]
        # image_to_publish = image_to_publish[min_y:max_y, min_x: max_x]

        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
        thresh = cv2.erode(thresh, np.ones((8, 8), dtype=np.uint8))
        thresh = cv2.dilate(thresh, np.ones((3, 3), dtype=np.uint8))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, np.ones((11, 11), dtype=np.uint8))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, np.ones((5, 5), dtype=np.uint8))
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2:]
        for contour in contours:
            bx, by, bw, bh = cv2.boundingRect(contour)
            if bx < min_x or (bx + bw) > max_x or by < min_y or (by + bh) > max_y:
                continue

            aspect = bw / bh
            eps = abs(1 - aspect)
            if eps < 0.3:
                continue

            area = cv2.contourArea(contour)
            if area < 8000 or area > 14000:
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
                cropped_gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 5, 12
            )
            cropped_thresh = cv2.erode(cropped_thresh, np.ones((2, 2), dtype=np.uint8))

            cv2.imshow("cropped", cropped_thresh)
            plate_number1 = pytesseract.image_to_data(
                cropped_thresh,
                lang="eng",
                config="--oem 0 --psm 11 -c tessedit_char_whitelist=ABEKMHOPCTYX0123456789",
                output_type="data.frame"
            )
            cropped_thresh = rotate_image(cropped_thresh, 180)
            plate_number2 = pytesseract.image_to_data(
                cropped_thresh,
                lang="eng",
                config="--oem 0 --psm 11 -c tessedit_char_whitelist=ABEKMHOPCTYX0123456789",
                output_type="data.frame"
            )
            conf = -1
            text = ""
            plate_number1 = plate_number1[plate_number1.text.apply(lambda x: len(str(x).strip()) == 6)]
            if not plate_number1.empty:
                row = plate_number1.loc[plate_number1.conf.idxmax()]
                if row.conf > conf and "." not in str(row.text):
                    conf = row.conf
                    text = str(row.text).strip()
            plate_number2 = plate_number2[plate_number2.text.apply(lambda x: len(str(x).strip()) == 6)]
            if not plate_number2.empty:
                row = plate_number2.loc[plate_number2.conf.idxmax()]
                if row.conf > conf and "." not in str(row.text):
                    conf = row.conf
                    text = str(row.text).strip()
            if conf > 50:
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
