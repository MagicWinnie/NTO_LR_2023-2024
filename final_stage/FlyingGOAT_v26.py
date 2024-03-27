import math
import socket
from datetime import datetime
from enum import Enum
from typing import List, Tuple, Dict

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

host = '192.168.11.2'
port = 12345
addr = (host, port)

tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
tcp_socket.connect(addr)


class ServerResponse(Enum):
    NOT_FOUND: str = "not found"
    TICKET: str = "ticket"
    NOT_TICKET: str = "not ticket"


class Zone(Enum):
    ZONE_1: str = "Zone 1"
    ROAD: str = "Road"
    ZONE_2: str = "Zone 2"


raw_responses = open("raw_responses.txt", "w")


def talk_to_server(number) -> ServerResponse:
    global raw_responses
    data = str.encode(number)

    tcp_socket.send(data)

    data = tcp_socket.recv(1024)
    data = bytes.decode(data)
    data = data.strip()

    raw_responses.write(data + "\n")

    if data == "car not found":
        return ServerResponse.NOT_FOUND

    curr_time_raw, park_time_raw, status = data.split(";")
    curr_time_raw = curr_time_raw.strip()
    park_time_raw = park_time_raw.strip()
    status = status.strip()

    curr_time = datetime.strptime(curr_time_raw, "%H:%M:%S")
    park_time = datetime.strptime(park_time_raw, "%H:%M:%S")

    if status == "not paid" and (curr_time - park_time).seconds > 900:
        return ServerResponse.TICKET
    return ServerResponse.NOT_TICKET


rospy.init_node("FlyingGOAT")

get_telemetry = rospy.ServiceProxy("get_telemetry", srv.GetTelemetry)
navigate = rospy.ServiceProxy("navigate", srv.Navigate)
set_velocity = rospy.ServiceProxy("set_velocity", srv.SetVelocity)
set_effect = rospy.ServiceProxy("led/set_effect", SetLEDEffect)
land = rospy.ServiceProxy("land", Trigger)


def navigate_wait(x: float = 0, y: float = 0, z: float = 0, yaw: float = float("nan"), speed: float = 0.5,
                  frame_id: str = "", auto_arm: bool = False, tolerance: float = 0.1) -> None:
    navigate(x=x, y=y, z=z, yaw=yaw, speed=speed, frame_id=frame_id, auto_arm=auto_arm)

    while not rospy.is_shutdown():
        telem = get_telemetry(frame_id="navigate_target")
        if math.sqrt(telem.x ** 2 + telem.y ** 2 + telem.z ** 2) < tolerance:
            break
        rospy.sleep(0.2)


def land_wait() -> None:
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
    h, w = cv2_image.shape[:2]

    newcameramtx, roi = cv2.getOptimalNewCameraMatrix(camera_matrix, dist_coeffs, (w, h), 1, (w, h))
    dst = cv2.undistort(cv2_image, camera_matrix, dist_coeffs, None, newcameramtx)
    x, y, w, h = roi
    dst = dst[y: y + h, x: x + w]
    height_or, width_or, depth_or = cv2_image.shape
    height_un, width_un, depth_un = dst.shape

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


def rotate_image(mat, angle: float):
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


class Car:
    def __init__(self, zone: Zone) -> None:
        self.x_sum: float = 0
        self.y_sum: float = 0
        self.count: int = 0
        self.plate: str = ""
        self.conf: float = -1
        self.ticket: str = ""
        self.zone: Zone = zone

    def __repr__(self) -> str:
        return f"Car({self.x_sum}, {self.y_sum}, {self.count}, {self.plate}, {self.conf})"


def distance(x1: float, y1: float, x2: float, y2: float) -> float:
    return ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5


cars: List[Car] = []
threshold_coord: float = 0.4
curr_zone: Zone = Zone.ZONE_1


@long_callback
def img_callback(msg):
    global counter, cars, threshold_coord, curr_zone, do_recognition
    percent = 0.4
    image = bridge.imgmsg_to_cv2(msg, "bgr8")

    image_to_publish = image.copy()
    image_text_rec = image.copy()
    image = adjust_contrast_brightness(image, contrast=5)

    # draw area in which everything is recognized
    image_to_publish = image.copy()
    try:
        min_y, max_y = int(percent * image.shape[0]), int((1 - percent) * image.shape[0])
        min_x, max_x = int(0.7 * percent * image.shape[1]), int((1 - 0.7 * percent) * image.shape[1])
        cv2.line(image_to_publish, (min_x, min_y), (min_x, max_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (min_x, max_y), (max_x, max_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (max_x, max_y), (max_x, min_y), (190, 190, 190), 2)
        cv2.line(image_to_publish, (max_x, min_y), (min_x, min_y), (190, 190, 190), 2)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        if do_recognition:
            thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
            thresh = cv2.erode(thresh, np.ones((8, 8), dtype=np.uint8))
            thresh = cv2.dilate(thresh, np.ones((7, 7), dtype=np.uint8))
            thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, np.ones((11, 11), dtype=np.uint8))
            thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, np.ones((5, 5), dtype=np.uint8))
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2:]
            if image_pub_thresh.get_num_connections() > 0:
                image_pub_thresh.publish(bridge.cv2_to_imgmsg(cv2.cvtColor(thresh, cv2.COLOR_GRAY2BGR), "bgr8"))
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
                if area < 5000 or area > 14000:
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
                    cropped_gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 3, 14
                )
                cropped_thresh = cv2.erode(cropped_thresh, np.ones((2, 2), dtype=np.uint8))

                plate_number1: Dict = pytesseract.image_to_data(
                    cropped_thresh,
                    lang="eng",
                    config="--oem 0 --psm 11 -c tessedit_char_whitelist=ABEKMHOPCTYX0123456789",
                    output_type="dict"
                )
                cropped_thresh = rotate_image(cropped_thresh, 180)
                plate_number2: Dict = pytesseract.image_to_data(
                    cropped_thresh,
                    lang="eng",
                    config="--oem 0 --psm 11 -c tessedit_char_whitelist=ABEKMHOPCTYX0123456789",
                    output_type="dict"
                )
                confs = plate_number1["conf"] + plate_number2["conf"]
                texts = plate_number1["text"] + plate_number2["text"]
                confs_texts = [(conf, text) for conf, text in zip(confs, texts) if
                               conf != -1 and len(text.strip()) == 6]
                if confs_texts:
                    confs_texts.sort(key=lambda pair: pair[0])
                    confs, texts = zip(*confs_texts)

                    conf = confs[0]
                    text = texts[0].strip()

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


image_sub = rospy.Subscriber("main_camera/image_raw", Image, img_callback, queue_size=10, buff_size=320 * 240 * 3 * 50)


def transform_xyz_yaw(x: float, y: float, z: float, frame_from: str, frame_to: str) -> Tuple[float, float, float]:
    point_from = PointStamped()
    point_from.header.frame_id = frame_from
    point_from.point.x = x
    point_from.point.y = y
    point_from.point.z = z
    point_to = tf_buffer.transform(point_from, frame_to, rospy.Duration(0.2))
    return point_to.point.x, point_to.point.y, point_to.point.z


def explore_map(field_length: float = 5.3, field_width: float = 3.95, number_of_lines: int = 12,
                fly_height: float = 1.5,
                fly_speed: float = 0.2) -> None:
    global curr_zone
    for i in range(number_of_lines + 1):
        if i == 2:
            curr_zone = Zone.ROAD
        current_width = field_width / (number_of_lines / 2) * ((i + 1) // 2)
        current_length = (field_length - 0.3) * (((i + 2) // 2) % 2) + 0.3
        navigate_wait(current_width, current_length, fly_height, speed=fly_speed, frame_id="aruco_map")


SAFE_Z = 1.5  # safe altitude to fly (in meters)

# takeoff
navigate_wait(0, 0, SAFE_Z, frame_id="body", auto_arm=True)
navigate_wait(-0.2, 0, SAFE_Z, frame_id="aruco_map")

do_recognition = True
# fly all the map
navigate_wait(-0.2, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(0.75, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
curr_zone = Zone.ROAD
navigate_wait(0.75, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(1.5, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(1.5, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(2.25, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(2.25, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(3.0, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(3.0, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
curr_zone = Zone.ZONE_2
navigate_wait(3.95, 5.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
navigate_wait(3.95, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")

navigate_wait(0, 0, SAFE_Z, speed=0.3, frame_id="aruco_map")
rospy.sleep(1)
land_wait()

ind = 0
for car in cars:
    if car.zone != Zone.ROAD:
        result = talk_to_server(car.plate)
        if result == ServerResponse.NOT_FOUND:
            print(f"{ind + 1}. {car.plate}, car on {car.zone.value}, {ServerResponse.NOT_TICKET.value}")
        else:
            print(f"{ind + 1}. {car.plate}, car on {car.zone.value}, {result.value}")
    else:
        print(f"{ind + 1}. {car.plate}, car on {car.zone.value}")
    ind += 1

raw_responses.close()
