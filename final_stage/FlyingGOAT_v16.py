import math

import cv2
import numpy as np
import pytesseract
import rospy
from clover import srv, long_callback
from clover.srv import SetLEDEffect
from cv_bridge import CvBridge
from sensor_msgs.msg import Image, CameraInfo
from std_srvs.srv import Trigger
from tf2_geometry_msgs import PointStamped
from tf2_ros import Buffer, TransformListener

rospy.init_node("FlyingGOAT")

get_telemetry = rospy.ServiceProxy("get_telemetry", srv.GetTelemetry)
navigate = rospy.ServiceProxy("navigate", srv.Navigate)
set_velocity = rospy.ServiceProxy("set_velocity", srv.SetVelocity)
set_effect = rospy.ServiceProxy("led/set_effect", SetLEDEffect)
land = rospy.ServiceProxy("land", Trigger)


def navigate_wait(x=0.0, y=0.0, z=0.0, yaw=float("nan"), speed=0.5, frame_id="", auto_arm=False, tolerance=0.1):
    navigate(x=x, y=y, z=z, yaw=yaw, speed=speed, frame_id=frame_id, auto_arm=auto_arm)

    while not rospy.is_shutdown():
        telem = get_telemetry(frame_id="navigate_target")
        if math.sqrt(telem.x ** 2 + telem.y ** 2 + telem.z ** 2) < tolerance:
            break
        rospy.sleep(0.2)


def land_wait():
    land()
    while get_telemetry().armed:
        rospy.sleep(0.2)


do_recognition = False
# inits
bridge = CvBridge()
tf_buffer = Buffer()
listener = TransformListener(tf_buffer)
image_pub = rospy.Publisher("FlyingGOAT/result", Image, queue_size=1)
image_pub_thresh = rospy.Publisher("FlyingGOAT/thresh", Image, queue_size=1)
# read camera info
camera_info = rospy.wait_for_message("main_camera/camera_info", CameraInfo)
camera_matrix = np.reshape(np.array(camera_info.K, dtype="float64"), (3, 3))
dist_coeffs = np.array(camera_info.D, dtype="float64")
object_point = np.array(
    [
        (-26.5 / 2, -7.5 / 2, 0),
        (26.5 / 2, -7.5 / 2, 0),
        (26.5 / 2, 7.5 / 2, 0),
        (-26.5 / 2, 7.5 / 2, 0),
    ]
)

counter = 0


def get_undistorted_image(cv2_image):
    # Чтение из файла
    h, w = cv2_image.shape[:2]
    # Получение исправленной матрицы
    newcameramtx, roi = cv2.getOptimalNewCameraMatrix(camera_matrix, dist_coeffs, (w, h), 1, (w, h))
    dst = cv2.undistort(cv2_image, camera_matrix, dist_coeffs, None, newcameramtx)  # Исправление изображение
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


class Car:
    def __init__(self, zone):
        self.x_sum = 0
        self.y_sum = 0
        self.count = 0
        self.plate = ""
        self.conf = -1
        self.zone = zone

    def __repr__(self):
        return f"Car({self.x_sum}, {self.y_sum}, {self.count}, {self.plate}, {self.conf})"


def distance(x1, y1, x2, y2):
    return ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5


cars = []
threshold_coord = 0.4
curr_zone = "Zone 1"


@long_callback
def img_callback(msg):
    global counter, cars, threshold_coord, curr_zone
    percent = 0.08
    image = bridge.imgmsg_to_cv2(msg, "bgr8")

    # image = get_undistorted_image(image)

    image_to_publish = image.copy()
    image_text_rec = image.copy()
    image = adjust_contrast_brightness(image, contrast=5)

    # draw area in which everything is recognized
    image_to_publish = image.copy()
    try:
        min_y, max_y = int(percent * image.shape[0]), int((1 - percent) * image.shape[0])
        min_x, max_x = int(1.5 * percent * image.shape[1]), int((1 - 1.5 * percent) * image.shape[1])
        cv2.line(image_to_publish, (min_x, min_y), (min_x, max_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (min_x, max_y), (max_x, max_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (max_x, max_y), (max_x, min_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (max_x, min_y), (min_x, min_y), (190, 190, 190), 2)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        if do_recognition and counter % 2 == 0:
            thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
            thresh = cv2.erode(thresh, np.ones((8, 8), dtype=np.uint8))
            thresh = cv2.dilate(thresh, np.ones((3, 3), dtype=np.uint8))
            thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, np.ones((11, 11), dtype=np.uint8))
            thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, np.ones((5, 5), dtype=np.uint8))
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2:]
            if image_pub_thresh.get_num_connections() > 0:
                image_pub_thresh.publish(bridge.cv2_to_imgmsg(cv2.cvtColor(thresh, cv2.COLOR_GRAY2BGR), "bgr8"))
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

                if text:
                    text = correct_number(text)
                    print(text, conf)

                    _, _, tvec = cv2.solvePnP(
                        np.array(object_point, dtype="float32"),
                        np.array(
                            [(bx, by + bh), (bx + bw, by + bh), (bx + bw, by), (bx, by)], dtype="float32"
                        ),
                        camera_matrix,
                        dist_coeffs,
                    )
                    cx_map, cy_map, _ = transform_xyz_yaw(
                        tvec[0][0], tvec[1][0], tvec[2][0], "main_camera_optical", "aruco_map"
                    )
                    for i in range(len(cars)):
                        distance_to_car = distance(
                            cx_map, cy_map, cars[i].x_sum / cars[i].count, cars[i].y_sum / cars[i].count
                        )
                        if distance_to_car < threshold_coord:
                            cars[i].x_sum += cx_map
                            cars[i].y_sum += cy_map
                            cars[i].count += 1
                            if conf > cars[i].conf:
                                cars[i].plate = text
                                cars[i].conf = conf
                            break
                    else:
                        new_car = Car(curr_zone)
                        new_car.x_sum = cx_map
                        new_car.y_sum = cy_map
                        new_car.count = 1
                        new_car.plate = text
                        new_car.conf = conf
                        cars.append(new_car)
    except KeyboardInterrupt as e:
        print("Some error in CV. Ignoring...")
        print(e)

    counter += 1
    if image_pub.get_num_connections() > 0:
        image_pub.publish(bridge.cv2_to_imgmsg(image_to_publish, "bgr8"))


image_sub = rospy.Subscriber("main_camera/image_raw", Image, img_callback)


def transform_xyz_yaw(x, y, z, framefrom, frameto):
    point_from = PointStamped()
    point_from.header.frame_id = framefrom
    point_from.point.x = x
    point_from.point.y = y
    point_from.point.z = z
    point_to = tf_buffer.transform(point_from, frameto, rospy.Duration(0.2))
    return point_to.point.x, point_to.point.y, point_to.point.z


#### CHECK THIS VALUE!!!!! ####
SAFE_Z = 1.5  # safe altitude to fly (in meters)

# takeoff
navigate_wait(0, 0, SAFE_Z, frame_id="body", auto_arm=True)

do_recognition = True
# fly all the map
navigate_wait(0.0, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(0.75, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
curr_zone = "Road"
navigate_wait(0.75, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(1.5, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(1.5, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(2.25, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(2.25, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(3.0, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(3.0, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
curr_zone = "Zone 2"
navigate_wait(3.8, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(3.8, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
do_recognition = False

navigate_wait(0, 0, SAFE_Z, speed=0.3, frame_id="aruco_map")
rospy.sleep(1)
land_wait()

ind = 0
for car in cars:
    print(f"{ind + 1}. {car.plate}, car on {car.zone}")
    ind += 1
