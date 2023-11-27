import math
import rospy
import cv2
import numpy as np
from clover import srv, long_callback
from clover.srv import SetLEDEffect
from cv_bridge import CvBridge
from sensor_msgs.msg import Image, CameraInfo
from tf2_geometry_msgs import PointStamped
from std_srvs.srv import Trigger
import tf2_ros
from statistics import mean


rospy.init_node("FlyingGOAT")

get_telemetry = rospy.ServiceProxy("get_telemetry", srv.GetTelemetry)
navigate = rospy.ServiceProxy("navigate", srv.Navigate)
set_velocity = rospy.ServiceProxy("set_velocity", srv.SetVelocity)
set_effect = rospy.ServiceProxy("led/set_effect", SetLEDEffect)
land = rospy.ServiceProxy("land", Trigger)


def navigate_wait(x=0, y=0, z=0, yaw=float("nan"), speed=0.5, frame_id="", auto_arm=False, tolerance=0.1):
    navigate(x=x, y=y, z=z, yaw=yaw, speed=speed, frame_id=frame_id, auto_arm=auto_arm)

    while not rospy.is_shutdown():
        telem = get_telemetry(frame_id="navigate_target")
        if math.sqrt(telem.x**2 + telem.y**2 + telem.z**2) < tolerance:
            break
        rospy.sleep(0.2)


def land_wait():
    land()
    while get_telemetry().armed:
        rospy.sleep(0.2)


do_recognition = False
# color related
colors = {
    "blue": {"low": (91, 255, 255), "high": (180, 255, 255), "color": (127, 30, 0)},
    "green": {"low": (55, 255, 255), "high": (98, 255, 255), "color": (30, 127, 0)},
    "yellow": {"low": (4, 255, 255), "high": (41, 255, 255), "color": (0, 127, 127)},
    "red": {"low": (0, 255, 255), "high": (12, 255, 255), "color": (0, 30, 127)},
    "white": {"low": (0, 0, 255), "high": (0, 0, 255), "color": (127, 127, 127)},
}
# figures
figures = {
    "pentagon": {"green": {"x": [], "y": []}, "red": {"x": [], "y": []}},
    "circle": {"yellow": {"x": [], "y": []}, "white": {"x": [], "y": []}},
    "rhombus": {"yellow": {"x": [], "y": []}, "blue": {"x": [], "y": []}},
    "square": {"red": {"x": [], "y": []}, "green": {"x": [], "y": []}},
    "hexagon": {"blue": {"x": [], "y": []}},
}
# inits
bridge = CvBridge()
tf_buffer = tf2_ros.Buffer()
listener = tf2_ros.TransformListener(tf_buffer)
image_pub = rospy.Publisher("FlyingGOAT/result", Image, queue_size=1)
# read camera info
camera_info = rospy.wait_for_message("main_camera/camera_info", CameraInfo)
camera_matrix = np.reshape(np.array(camera_info.K, dtype="float64"), (3, 3))
dist_coeffs = np.array(camera_info.D, dtype="float64")
figure_side = 0.5
object_point = np.array(
    [
        (-figure_side / 2, -figure_side / 2, 0),
        (figure_side / 2, -figure_side / 2, 0),
        (figure_side / 2, figure_side / 2, 0),
        (-figure_side / 2, figure_side / 2, 0),
    ]
)


@long_callback
def img_callback(msg):
    percent = 0.2
    image = bridge.imgmsg_to_cv2(msg, "bgr8")

    image_to_publish = image.copy()
    min_y, max_y = int(percent * image.shape[0]), int((1 - percent) * image.shape[0])
    min_x, max_x = int(1.5 * percent * image.shape[1]), int((1 - 1.5 * percent) * image.shape[1])
    cv2.line(image_to_publish, (min_x, min_y), (min_x, max_y), (255, 0, 0), 2)
    cv2.line(image_to_publish, (min_x, max_y), (max_x, max_y), (255, 0, 0), 2)
    cv2.line(image_to_publish, (max_x, max_y), (max_x, min_y), (255, 0, 0), 2)
    cv2.line(image_to_publish, (max_x, min_y), (min_x, min_y), (255, 0, 0), 2)

    if do_recognition:
        set_effect(effect="blink", r=255, g=255, b=0)

        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        for color, values in colors.items():
            mask = cv2.inRange(hsv, values["low"], values["high"])
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2:]
            for contour in contours:
                bx, by, bw, bh = cv2.boundingRect(contour)
                if bx < min_x or (bx + bw) > max_x or by < min_y or (by + bh) > max_y:
                    continue

                M = cv2.moments(contour)
                if M["m00"] == 0:
                    continue
                x, y = int(M["m10"] / M["m00"]), int(M["m01"] / M["m00"])

                approx = cv2.approxPolyDP(contour, 0.04 * cv2.arcLength(contour, True), True)

                shape = ""
                if len(approx) == 4 and color in ("yellow", "blue"):
                    shape = "rhombus"
                elif len(approx) == 4 and color in ("red", "green"):
                    shape = "square"
                elif len(approx) == 5 and color in ("green", "red"):
                    shape = "pentagon"
                elif len(approx) == 6 and color == "blue":
                    shape = "hexagon"
                elif len(approx) > 6 and cv2.isContourConvex(approx) and color in ("yellow", "white"):
                    shape = "circle"
                text = f"{shape}, {color}"

                if shape:
                    cv2.drawContours(image_to_publish, [contour], 0, values["color"], 3)
                    text_size, _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                    cv2.rectangle(image_to_publish, (x, y), (x + text_size[0], y + text_size[1]), (255, 255, 255), -1)
                    cv2.putText(
                        image_to_publish, text, (x, y + text_size[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, values["color"], 2
                    )

                    _, _, tvec = cv2.solvePnP(
                        np.array(object_point, dtype="float32"),
                        np.array([(bx, by + bh), (bx + bw, by + bh), (bx + bw, by), (bx, by)], dtype="float32"),
                        camera_matrix,
                        dist_coeffs,
                    )
                    cX_map, cY_map, _ = transform_xyz_yaw(
                        tvec[0][0],
                        tvec[1][0],
                        tvec[2][0],
                        "main_camera_optical",
                        "aruco_map",
                    )

                    cX_map, cY_map = round(cX_map, 3), round(cY_map, 3)
                    if not figures[shape][color]["x"]:
                        print(f"{color} {shape}, coords = ({cX_map}, {cY_map})")

                    figures[shape][color]["x"].append(cX_map)
                    figures[shape][color]["y"].append(cY_map)
        set_effect(r=0, g=255, b=0)

    if image_pub.get_num_connections() > 0:
        image_pub.publish(bridge.cv2_to_imgmsg(image_to_publish, "bgr8"))


image_sub = rospy.Subscriber("main_camera/image_raw", Image, img_callback, queue_size=1)


def transform_xyz_yaw(x, y, z, framefrom, frameto):
    point_from = PointStamped()
    point_from.header.frame_id = framefrom
    # point_from.header.stamp = rospy.get_rostime()
    point_from.point.x = x
    point_from.point.y = y
    point_from.point.z = z
    point_to = tf_buffer.transform(point_from, frameto, rospy.Duration(0.2))
    return point_to.point.x, point_to.point.y, point_to.point.z


SAFE_Z = 1.2  # safe altitude to fly (in meters)

# takeoff (#1)
set_effect(effect="blink", r=0, g=0, b=255)
navigate_wait(0, 0, SAFE_Z, frame_id="body", auto_arm=True)
rospy.sleep(1)
# use green color while flying (#2)
set_effect(r=0, g=255, b=0)

do_recognition = True
navigate_wait(0.0, 5.2, SAFE_Z, speed=0.2, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(1.2, 5.2, SAFE_Z, speed=0.2, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(1.2, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(2.4, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(2.4, 5.2, SAFE_Z, speed=0.2, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(3.2, 5.2, SAFE_Z, speed=0.2, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(3.2, 0.3, SAFE_Z, speed=0.2, frame_id="aruco_map")
rospy.sleep(1)
do_recognition = False
set_effect(r=0, g=255, b=0)

# move to blue hexagon and land
x_hexagon, y_hexagon = mean(figures["hexagon"]["blue"]["x"]), mean(figures["hexagon"]["blue"]["y"])
navigate_wait(x_hexagon, y_hexagon, SAFE_Z, speed=0.2, frame_id="aruco_map")

set_effect(effect="blink", r=255, g=0, b=0)
navigate_wait(x_hexagon, y_hexagon, 0.6, speed=0.2, frame_id="aruco_map")
set_velocity(vx=0, vy=0, vz=-0.4, frame_id="body")
rospy.sleep(3)
land_wait()

# turn off led
set_effect(r=0, g=0, b=0)

# write result.txt
result = ""
for i, (shape, colors) in enumerate(figures.items()):
    result += f"{i + 1}) {shape.capitalize()} - {len(colors)}, Colors - "
    result += ",".join(list(map(str.capitalize, colors.keys())))
    result += " Coords - "
    for coords in colors.values():
        result += f"({round(mean(coords['x']), 3)}, {round(mean(coords['y']), 3)}), "
    result = result[:-2]
    result += "\n"
print(result)
with open("FlyingGOAT_result.txt", "w") as output_file:
    output_file.write(result)
