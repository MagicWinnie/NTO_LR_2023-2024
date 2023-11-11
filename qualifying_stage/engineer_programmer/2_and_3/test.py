import glob
import sys
import cv2
# from main import get_image, solution
from main_distance import get_image, solution

argv = sys.argv
if len(argv) != 2:
    print("Usage: python test.py <PATH TO FOLDER WITH IMAGES>")
    exit(1)
folder = argv[1].rstrip("/")

images = glob.glob(f"{folder}/*.png")
images.sort()

print("%-15s|%-40s|%-40s" % ("Correctness", "Solution", "Correct"))
print("-" * (15 + 40 + 40))
for image in images:
    img = cv2.imread(image, cv2.IMREAD_COLOR)
    img_blurred = cv2.blur(img, (60, 60))
    # img_blurred = cv2.GaussianBlur(img, (111, 111), 0)
    img_resized = cv2.resize(img_blurred, (int(img_blurred.shape[1] * 0.3), int(img_blurred.shape[0] * 0.3)))

    _, buffer = cv2.imencode(".jpg", img_resized)
    hex_string = " ".join(map(lambda x: hex(x).replace("0x", ""), buffer))

    img_decoded = get_image(hex_string)

    name_correct = image.replace(f"{folder}/", "").replace(".png", "")
    name_solution = solution(img_decoded)

    print("%-15s|%-40s|%-40s" % (name_solution == name_correct, name_solution, name_correct))
