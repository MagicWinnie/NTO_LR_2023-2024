import string
import cv2
import numpy as np
from sklearn import metrics, svm
from sklearn.model_selection import train_test_split
from scipy.ndimage import convolve
from scipy import ndimage


def get_image(string):
    inp_img = np.frombuffer(bytes([int(i, 16) for i in string.split()]), np.uint8)
    img = cv2.imdecode(inp_img, cv2.IMREAD_COLOR)
    return img


def nudge_dataset(X, Y, size):
    direction_vectors = [
        [[0, 1, 0], [0, 0, 0], [0, 0, 0]],
        [[0, 0, 0], [1, 0, 0], [0, 0, 0]],
        [[0, 0, 0], [0, 0, 1], [0, 0, 0]],
        [[0, 0, 0], [0, 0, 0], [0, 1, 0]],
    ]

    shift = lambda x, w: convolve(x.reshape((size, size)), mode="constant", weights=w).ravel()
    X = np.concatenate([X] + [np.apply_along_axis(shift, 1, X, vector) for vector in direction_vectors])
    Y = np.concatenate([Y for _ in range(5)], axis=0)
    return X, Y


SIZE_TEXT_GEN = (256, 256)
SIZE = (16, 16)
ALPHABET = string.ascii_uppercase + string.digits.replace("0", "")
FONTS = (
    cv2.FONT_HERSHEY_SIMPLEX,
    cv2.FONT_HERSHEY_DUPLEX,
    cv2.FONT_HERSHEY_COMPLEX,
    cv2.FONT_HERSHEY_TRIPLEX,
)
X, y = [], []
for char in ALPHABET:
    for font in FONTS:
        if char == "I" and font in (3, 4):
            continue
        for style in ("regular", "italic"):
            # if char == "B" and font in (0, 2) and style == "italic":
            #     continue
            for font_thickness in 20, 30:
                for skew_coeff in (1,):
                    image = np.zeros(SIZE_TEXT_GEN, dtype=np.uint8)
                    # font_cv2 = font | cv2.FONT_ITALIC if "italic" in style else font
                    font_cv2 = font
                    font_scale = 8
                    (width, height), baseline = cv2.getTextSize(char, font_cv2, font_scale, font_thickness)
                    cv2.putText(
                        image,
                        char,
                        ((SIZE_TEXT_GEN[1] - width) // 2, SIZE_TEXT_GEN[0] - (SIZE_TEXT_GEN[0] - height) // 2),
                        font_cv2,
                        font_scale,
                        255,
                        font_thickness,
                        cv2.LINE_AA,
                    )

                    contours, _ = cv2.findContours(image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    boundRect, contour = (cv2.boundingRect(contours[0]), contours[0])

                    rectX = boundRect[0]
                    rectY = boundRect[1]
                    rectWidth = boundRect[2]
                    rectHeight = boundRect[3]

                    # crop the char & leave only it
                    cropped = np.zeros(image.shape, dtype=np.uint8)
                    cv2.drawContours(cropped, [contour], 0, 255, -1)
                    cropped = (cropped & image)[rectY : rectY + rectHeight, rectX : rectX + rectWidth]

                    # resize so everything is one size
                    if rectWidth < 0.3 * rectHeight:
                        r = SIZE_TEXT_GEN[0] / cropped.shape[0]
                        cropped = cv2.resize(cropped, (int(cropped.shape[1] * r), int(cropped.shape[0] * r)))
                        cropped = cv2.copyMakeBorder(
                            cropped,
                            0,
                            0,
                            (SIZE_TEXT_GEN[0] - rectWidth) // 2,
                            (SIZE_TEXT_GEN[0] - rectWidth) // 2,
                            cv2.BORDER_CONSTANT,
                            value=0,
                        )
                    else:
                        cropped = cv2.resize(cropped, SIZE_TEXT_GEN)

                    # calculate matrix of coefficients of blocks
                    char_coeff = cv2.resize(cropped, SIZE, interpolation=cv2.INTER_AREA)
                    if style == "italic":
                        pts1 = np.float32([[0, SIZE[1]], [SIZE[0] // 2, 0], [SIZE[0], SIZE[1]]])
                        pts2 = np.float32([[0, SIZE[1]], [int(SIZE[0] * skew_coeff), 0], [SIZE[0], SIZE[1]]])
                        M = cv2.getAffineTransform(pts1, pts2)
                        char_coeff = cv2.warpAffine(char_coeff, M, (int(SIZE[0] * 1.5), SIZE[1]))
                        contours, _ = cv2.findContours(char_coeff, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

                        boundRect, contour = (cv2.boundingRect(contours[0]), contours[0])

                        rectX = boundRect[0]
                        rectY = boundRect[1]
                        rectWidth = boundRect[2]
                        rectHeight = boundRect[3]
                        char_coeff = char_coeff[rectY : rectY + rectHeight, rectX : rectX + rectWidth]
                        char_coeff = cv2.resize(char_coeff, SIZE, interpolation=cv2.INTER_AREA)

                    # cv2.imshow("char_coeff", char_coeff)
                    # cv2.waitKey(0)

                    X.append(char_coeff)
                    y.append(char)

                    for ksize in (1, 1), (2, 2):
                        image_tmp = np.copy(char_coeff)
                        image_tmp = cv2.blur(image_tmp, ksize)
                        X.append(image_tmp)
                        y.append(char)
                    for stddev in 4, 6, 8, 10, 12:
                        image_tmp = np.copy(char_coeff)

                        mean = 0
                        noise = np.zeros(char_coeff.shape, np.uint8)
                        cv2.randn(noise, mean, stddev)
                        image_tmp = cv2.add(char_coeff, noise)

                        X.append(image_tmp)
                        y.append(char)
                    # for ksize in (1, 1), (2, 2):
                    #     for stddev in 4, 6, 8, 10, 12:
                    #         image_tmp = np.copy(char_coeff)

                    #         mean = 0
                    #         noise = np.zeros(char_coeff.shape, np.uint8)
                    #         cv2.randn(noise, mean, stddev)
                    #         image_tmp = cv2.add(char_coeff, noise)

                    #         image_tmp = cv2.blur(image_tmp, ksize)
                    #         X.append(image_tmp)
                    #         y.append(char)

                    # cv2.imshow("char", image_tmp)
                    # cv2.imshow("char", char_coeff)
                    # cv2.waitKey(0)

n_samples = len(X)
data = np.array(X).reshape((n_samples, -1))

X_train, X_test, y_train, y_test = train_test_split(data, y, test_size=0.3, shuffle=True, random_state=42)
X_train, y_train = nudge_dataset(X_train, y_train, SIZE[0])

# clf = KNeighborsClassifier(5)
clf = svm.SVC(C=2.2, decision_function_shape="ovr", random_state=42)
# from sklearn.ensemble import RandomForestClassifier
# clf = RandomForestClassifier(max_depth=45, n_estimators=20, max_features=20, random_state=42)
clf.fit(X_train, y_train)

# predicted = clf.predict(X_test)

# print(f"Classification report for classifier {clf}:\n" f"{metrics.classification_report(y_test, predicted)}\n")

img = get_image(input())
# cv2.imshow("img", img)
# cv2.waitKey(0)
img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

dst = cv2.Canny(img_gray, 50, 200, None, 3)
lines = cv2.HoughLines(dst, 1, np.pi / 180, 70, None, 0, 0)
angle = 0
# img_c = np.copy(img)
if lines is not None:
    # rho = lines[0][0][0]
    theta = lines[0][0][1]
    # a = np.cos(theta)
    # b = np.sin(theta)
    angle = np.pi / 2 - theta
    # x0 = a * rho
    # y0 = b * rho
    # pt1 = (int(x0 + 1000 * (-b)), int(y0 + 1000 * (a)))
    # pt2 = (int(x0 - 1000 * (-b)), int(y0 - 1000 * (a)))
    # cv2.line(img_c, pt1, pt2, (0, 0, 255), 3, cv2.LINE_AA)
img = ndimage.rotate(img, -np.degrees(angle), cval=255)
img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
# cv2.imshow("img_c", img_c)
# cv2.imshow("img", img)
# cv2.waitKey(0)

_, img_thresh = cv2.threshold(img_gray, 128, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
contours, _ = cv2.findContours(img_thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (24, 24))
dilated = cv2.dilate(img_thresh, kernel)
contours_spaces, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
contour_spaces_bounds = [[cv2.boundingRect(c), c, False] for c in contours_spaces]
contour_spaces_bounds.sort(key=lambda x: x[0])
# print(len(contour_spaces_bounds))
# for b, _, _ in contour_spaces_bounds:
#     print(b)
# tmp_image = cv2.cvtColor(dilated, cv2.COLOR_GRAY2BGR)
# cv2.drawContours(tmp_image, contours_spaces, 0, (0, 255, 0), 3)
# cv2.imshow("dilated", tmp_image)
# cv2.waitKey(0)


contour_bounds = [(cv2.boundingRect(c), c) for c in contours]
contour_bounds.sort(key=lambda x: x[0])

result = ""
for boundRect, contour in contour_bounds:
    rectX = boundRect[0]
    rectY = boundRect[1]
    rectWidth = boundRect[2]
    rectHeight = boundRect[3]
    if rectWidth * rectHeight < 0.0001 * img.shape[0] * img.shape[1]:
        continue

    # crop the char & leave only it
    cropped = np.zeros(img_thresh.shape, dtype=np.uint8)
    cv2.drawContours(cropped, [contour], 0, 255, -1)
    cropped = (cropped & img_thresh)[rectY : rectY + rectHeight, rectX : rectX + rectWidth]
    ratio = cropped.shape[0] / cropped.shape[1]
    # if ratio < 0.25 or ratio > 1.75:
    #     continue
    # cv2.imshow("cropped", cropped)
    # cv2.waitKey(0)
    if rectWidth < 0.3 * rectHeight:
        r = SIZE_TEXT_GEN[0] / cropped.shape[0]
        cropped = cv2.resize(cropped, (int(cropped.shape[1] * r), int(cropped.shape[0] * r)))
        cropped = cv2.copyMakeBorder(
            cropped,
            0,
            0,
            (SIZE_TEXT_GEN[0] - rectWidth) // 2,
            (SIZE_TEXT_GEN[0] - rectWidth) // 2,
            cv2.BORDER_CONSTANT,
            value=0,
        )
    else:
        cropped = cv2.resize(cropped, SIZE_TEXT_GEN)
    cropped = cv2.resize(cropped, SIZE, interpolation=cv2.INTER_AREA)

    chosen_char = clf.predict([cropped.flatten()])[0]
    for i in range(len(contour_spaces_bounds)):
        if (
            rectX > contour_spaces_bounds[i][0][0] + contour_spaces_bounds[i][0][2]
            and contour_spaces_bounds[i][2] is False
        ):
            result += " "
            contour_spaces_bounds[i][2] = True
            break
    result += chosen_char
print(result.strip())
