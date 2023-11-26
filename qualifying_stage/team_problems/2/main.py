import math
import rospy
import cv2
from clover import srv, long_callback
from clover.srv import SetLEDEffect
from cv_bridge import CvBridge
from sensor_msgs.msg import Image, CameraInfo
from geometry_msgs.msg import Point
from tf2_geometry_msgs import PointStamped
from std_srvs.srv import Trigger
import tf2_ros
import image_geometry
from statistics import mode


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
camera_model = image_geometry.PinholeCameraModel()
camera_model.fromCameraInfo(rospy.wait_for_message("main_camera/camera_info", CameraInfo))


@long_callback
def img_callback(msg):
    image = bridge.imgmsg_to_cv2(msg, "bgr8")
    if do_recognition:
        set_effect(effect="blink", r=255, g=255, b=0)

        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        for color, values in colors.items():
            mask = cv2.inRange(hsv, values["low"], values["high"])
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2:]
            for contour in contours:
                bx, by, bw, bh = cv2.boundingRect(contour)
                percent = 0.1
                if (
                    bx < percent * image.shape[1]
                    or by < 1.5 * percent * image.shape[0]
                    or (bx + bw) > (1 - percent) * image.shape[1]
                    or (by + bh) > (1 - 1.5 * percent) * image.shape[0]
                ):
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
                    cv2.drawContours(image, [contour], 0, values["color"], 3)
                    text_size, _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                    cv2.rectangle(image, (x, y), (x + text_size[0], y + text_size[1]), (255, 255, 255), -1)
                    cv2.putText(image, text, (x, y + text_size[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, values["color"], 2)

                    altitude = get_telemetry("aruco_map").z
                    xy3d = img_xy_to_point((x, y), altitude)
                    target = PointStamped(header=msg.header, point=xy3d)
                    target.header.stamp = rospy.get_rostime()
                    point = tf_buffer.transform(target, "aruco_map", timeout=rospy.Duration(0.2))
                    cX_map, cY_map = round(point.point.x, 3), round(point.point.y, 3)
                    print(f"{color} {shape}, coords = ({cX_map}, {cY_map})")

                    figures[shape][color]["x"].append(cX_map)
                    figures[shape][color]["y"].append(cY_map)

    if image_pub.get_num_connections() > 0:
        image_pub.publish(bridge.cv2_to_imgmsg(image, "bgr8"))


image_sub = rospy.Subscriber("main_camera/image_raw_throttled", Image, img_callback, queue_size=1)


def img_xy_to_point(xy, dist):
    xy_rect = camera_model.rectifyPoint(xy)
    ray = camera_model.projectPixelTo3dRay(xy_rect)
    return Point(x=ray[0] * dist, y=ray[1] * dist, z=dist)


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

percent = 0.2
for shape in figures:
    for color in figures[shape]:
        for coord in figures[shape][color]:
            length = len(figures[shape][color][coord])
            figures[shape][color][coord].sort()
            figures[shape][color][coord] = figures[shape][color][coord][int(percent * length) : int(-percent * length)]

# move to blue hexagon and land (#4)
x_hexagon = mode(figures["hexagon"]["blue"]["x"])
y_hexagon = mode(figures["hexagon"]["blue"]["y"])
navigate_wait(x_hexagon, y_hexagon, SAFE_Z, speed=0.2, frame_id="aruco_map")

do_recognition = True
set_effect(effect="blink", r=255, g=255, b=0)
rospy.sleep(2)
do_recognition = False
set_effect(effect="blink", r=0, g=255, b=0)

x_hexagon = mode(figures["hexagon"]["blue"]["x"])
y_hexagon = mode(figures["hexagon"]["blue"]["y"])
navigate_wait(x_hexagon, y_hexagon, SAFE_Z, speed=0.1, frame_id="aruco_map")

set_effect(effect="blink", r=255, g=0, b=0)
rospy.sleep(1)
navigate_wait(x_hexagon, y_hexagon, 0.3, speed=0.1, frame_id="aruco_map")
land_wait()

# turn off led
set_effect(r=0, g=0, b=0)

# write result.txt (#5)
result = ""
for i, (shape, colors) in enumerate(figures.items()):
    result += f"{i + 1}) {shape.capitalize()} - {len(colors)}, Colors - "
    result += ",".join(list(map(str.capitalize, colors.keys())))
    result += " Coords - "
    for coords in colors.values():
        result += f"({mode(coords['x'])}, {mode(coords['y'])}),"
    result = result[:-1]
    result += "\n"
print(result)
with open("FlyingGOAT_result.txt", "w") as output_file:
    output_file.write(result)
