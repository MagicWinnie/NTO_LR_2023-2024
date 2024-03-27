import cv2

img = cv2.imread("cheb.png", cv2.IMREAD_COLOR)
_, buffer = cv2.imencode(".jpg", img)
hex_string = " ".join(map(lambda x: hex(x).replace("0x", ""), buffer))
print(hex_string)
