import math
import rospy
import cv2
import numpy as np
from clover import srv, long_callback
from clover.srv import SetLEDEffect
from cv_bridge import CvBridge
from sensor_msgs.msg import Image, CameraInfo
from std_srvs.srv import Trigger
import tf2_ros
import tf2_geometry_msgs


rospy.init_node("FlyingGOAT")

get_telemetry = rospy.ServiceProxy("get_telemetry", srv.GetTelemetry)
navigate = rospy.ServiceProxy("navigate", srv.Navigate)
navigate_global = rospy.ServiceProxy("navigate_global", srv.NavigateGlobal)
set_position = rospy.ServiceProxy("set_position", srv.SetPosition)
set_velocity = rospy.ServiceProxy("set_velocity", srv.SetVelocity)
set_attitude = rospy.ServiceProxy("set_attitude", srv.SetAttitude)
set_rates = rospy.ServiceProxy("set_rates", srv.SetRates)
set_effect = rospy.ServiceProxy("led/set_effect", SetLEDEffect)
land = rospy.ServiceProxy("land", Trigger)


def navigate_wait(x=0, y=0, z=0, yaw=float("nan"), speed=0.5, frame_id="", auto_arm=False, tolerance=0.2):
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


class ComputerVision:
    def __init__(self):
        self.do_recognition = False
        # color related
        self.colors = {
            "blue": {
                "h_low": 91,
                "s_low": 255,
                "v_low": 255,
                "h_high": 180,
                "s_high": 255,
                "v_high": 255,
                "color": (127, 30, 0),
            },
            "green": {
                "h_low": 55,
                "s_low": 255,
                "v_low": 255,
                "h_high": 98,
                "s_high": 255,
                "v_high": 255,
                "color": (30, 127, 0),
            },
            "yellow": {
                "h_low": 4,
                "s_low": 255,
                "v_low": 255,
                "h_high": 41,
                "s_high": 255,
                "v_high": 255,
                "color": (0, 127, 127),
            },
            "red": {
                "h_low": 0,
                "s_low": 255,
                "v_low": 255,
                "h_high": 12,
                "s_high": 255,
                "v_high": 255,
                "color": (0, 30, 127),
            },
            "white": {
                "h_low": 0,
                "s_low": 0,
                "v_low": 255,
                "h_high": 0,
                "s_high": 0,
                "v_high": 255,
                "color": (127, 127, 127),
            },
        }
        # figures
        self.figures = {
            "pentagon": {"green": {"x": 0, "y": 0, "count": 0}, "red": {"x": 0, "y": 0, "count": 0}},
            "circle": {"yellow": {"x": 0, "y": 0, "count": 0}, "white": {"x": 0, "y": 0, "count": 0}},
            "rhombus": {"yellow": {"x": 0, "y": 0, "count": 0}, "blue": {"x": 0, "y": 0, "count": 0}},
            "square": {"red": {"x": 0, "y": 0, "count": 0}, "green": {"x": 0, "y": 0, "count": 0}},
            "hexagon": {"blue": {"x": 0, "y": 0, "count": 0}},
        }
        # camera parameters
        self.cameraMatrix = np.zeros((3, 3), dtype="float64")
        self.distCoeffs = np.zeros((8, 1), dtype="float64")
        self.has_cam_info = False
        self.figure_side = 0.5
        self.objectPoint = np.array(
            [
                (-self.figure_side / 2, -self.figure_side / 2, 0),
                (self.figure_side / 2, -self.figure_side / 2, 0),
                (self.figure_side / 2, self.figure_side / 2, 0),
                (-self.figure_side / 2, self.figure_side / 2, 0),
            ]
        )
        # inits
        self.image_raw = np.zeros((240, 320, 3), dtype="uint8")
        self.bridge = CvBridge()
        self.camera_info_sub = rospy.Subscriber("/main_camera/camera_info", CameraInfo, self.camera_info_clb)
        self.image_sub = rospy.Subscriber("/main_camera/image_raw_throttled", Image, self.img_callback, queue_size=1)
        self.image_pub = rospy.Publisher("FlyingGOAT/result", Image, queue_size=1)
        self.tf_buffer = tf2_ros.Buffer()
        self.listener = tf2_ros.TransformListener(self.tf_buffer)

    def camera_info_clb(self, msg):
        if not self.has_cam_info:
            self.has_cam_info = True
            self.distCoeffs = np.array(msg.D, dtype="float64")
            self.cameraMatrix = np.reshape(np.array(msg.K, dtype="float64"), (3, 3))

    def img_callback(self, msg):
        self.image_raw = self.bridge.imgmsg_to_cv2(msg, "bgr8")
        if self.do_recognition:
            set_effect(effect="blink", r=255, g=255, b=0)
            self.recognition()
            set_effect(r=0, g=255, b=0)
        else:
            self.image_pub.publish(self.bridge.cv2_to_imgmsg(self.image_raw, "bgr8"))  # mono8

    @long_callback
    def recognition(self):
        hsv = cv2.cvtColor(self.image_raw, cv2.COLOR_BGR2HSV)
        img = self.image_raw.copy()
        for color, values in self.colors.items():
            mask = cv2.inRange(
                hsv,
                (values["h_low"], values["s_low"], values["v_low"]),
                (values["h_high"], values["s_high"], values["v_high"]),
            )
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2:]
            for contour in contours:
                bx, by, bw, bh = cv2.boundingRect(contour)
                percent = 0.05
                if (
                    bx < percent * img.shape[1]
                    or by < percent * img.shape[0]
                    or (bx + bw) > (1 - percent) * img.shape[1]
                    or (by + bh) > (1 - percent) * img.shape[0]
                ):
                    continue

                approx = cv2.approxPolyDP(contour, 0.04 * cv2.arcLength(contour, True), True)

                M = cv2.moments(contour)
                if M["m00"] != 0:
                    x = int(M["m10"] / M["m00"])
                    y = int(M["m01"] / M["m00"])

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
                        cv2.drawContours(img, [contour], 0, values["color"], 3)
                        text_size, _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                        cv2.rectangle(img, (x, y), (x + text_size[0], y + text_size[1]), (255, 255, 255), -1)
                        cv2.putText(
                            img,
                            text,
                            (x, y + text_size[1]),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            values["color"],
                            2,
                        )

                        _, _, tvec = cv2.solvePnP(
                            np.array(self.objectPoint, dtype="float32"),
                            np.array([(bx, by + bh), (bx + bw, by + bh), (bx + bw, by), (bx, by)], dtype="float32"),
                            self.cameraMatrix,
                            self.distCoeffs,
                        )
                        cX_map, cY_map, _ = self.transform_xyz_yaw(
                            tvec[0][0],
                            tvec[1][0],
                            tvec[2][0],
                            "main_camera_optical",
                            "aruco_map",
                        )
                        print(f"{color} {shape}, coords = ({round(cX_map, 3)}, {round(cY_map, 3)})")

                        self.figures[shape][color]["x"] += cX_map
                        self.figures[shape][color]["y"] += cY_map
                        self.figures[shape][color]["count"] += 1

        self.image_pub.publish(self.bridge.cv2_to_imgmsg(img, "bgr8"))  # mono8

    def transform_xyz_yaw(self, x, y, z, framefrom, frameto):
        point_from = tf2_geometry_msgs.PointStamped()
        point_from.header.frame_id = framefrom
        point_from.header.stamp = rospy.get_rostime()
        point_from.point.x = x
        point_from.point.y = y
        point_from.point.z = z
        point_to = self.tf_buffer.transform(point_from, frameto, rospy.Duration(0.2))
        return point_to.point.x, point_to.point.y, point_to.point.z


SAFE_Z = 1.2  # safe altitude to fly (in meters)

cr = ComputerVision()

# takeoff (#1)
set_effect(effect="blink", r=0, g=0, b=255)
navigate_wait(0, 0, SAFE_Z, frame_id="body", auto_arm=True)
cr.do_recognition = True
rospy.sleep(1)
# use green color while flying (#2)
set_effect(r=0, g=255, b=0)

navigate_wait(0.0, 5.2, SAFE_Z, speed=0.3, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(1.2, 5.2, SAFE_Z, speed=0.3, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(1.2, 0.3, SAFE_Z, speed=0.3, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(2.4, 0.3, SAFE_Z, speed=0.3, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(2.4, 5.2, SAFE_Z, speed=0.3, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(3.2, 5.2, SAFE_Z, speed=0.3, frame_id="aruco_map")
rospy.sleep(1)
navigate_wait(3.2, 0.3, SAFE_Z, speed=0.3, frame_id="aruco_map")
rospy.sleep(1)

# move to blue hexagon and land (#4)
x_hexagon = cr.figures["hexagon"]["blue"]["x"] / cr.figures["hexagon"]["blue"]["count"]
y_hexagon = cr.figures["hexagon"]["blue"]["y"] / cr.figures["hexagon"]["blue"]["count"]
navigate_wait(x_hexagon, y_hexagon, SAFE_Z, frame_id="aruco_map")
cr.do_recognition = False
set_effect(effect="blink", r=255, g=0, b=0)
rospy.sleep(1)
navigate_wait(x_hexagon, y_hexagon, 0.8, frame_id="aruco_map")
rospy.sleep(1)
land_wait()

# turn off led
set_effect(r=0, g=0, b=0)

# write result.txt (#5)
result = ""
for i, (shape, colors) in enumerate(cr.figures.items()):
    result += f"{i + 1}) {shape.capitalize()} - {len(colors)}, Colors - "
    for color in colors:
        result += f"{color.capitalize()},"
    result += " Coords - "
    for color, coords in colors.items():
        result += f"({round(coords['x'] / coords['count'], 3)}, {round(coords['y'] / coords['count'], 3)}),"
    result = result[:-1]
    result += "\n"
print(result)
with open("FlyingGOAT_result.txt", "w") as output_file:
    output_file.write(result)
