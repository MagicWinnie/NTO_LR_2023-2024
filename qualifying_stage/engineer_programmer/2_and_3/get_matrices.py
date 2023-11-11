import glob
import sys
import cv2
import numpy as np


def crop_sign(img, H, W, thresh_low_black_bg, thresh_low_white_bg):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, threshold = cv2.threshold(gray, thresh_low_black_bg, 255, cv2.THRESH_BINARY_INV)
    if threshold[0][0] == 255:
        _, threshold = cv2.threshold(gray, thresh_low_white_bg, 255, cv2.THRESH_BINARY)

    y_nonzero, x_nonzero = np.nonzero(threshold)
    img = img[np.min(y_nonzero) : np.max(y_nonzero), np.min(x_nonzero) : np.max(x_nonzero)]

    img = cv2.resize(img, (W, H))

    return img


def main():
    argv = sys.argv
    if len(argv) != 2:
        print("Usage: python test.py <PATH TO FOLDER WITH IMAGES>")
        exit(1)
    folder = argv[1].rstrip("/")
    block_size = 4
    H = 256
    W = 256

    images = glob.glob(f"{folder}/*.png")
    images.sort()

    print(f"{images[0].split('/')[0]} = {{")
    for image in images:
        img = cv2.imread(image, cv2.IMREAD_COLOR)
        img_cropped = crop_sign(img, H, W, 230, 90)
        digit_coeff = np.zeros((block_size, block_size))
        for i in range(0, block_size):
            for j in range(0, block_size):
                roi = img_cropped[
                    i * H // block_size : i * H // block_size + H // block_size,
                    j * W // block_size : j * W // block_size + W // block_size,
                ]
                digit_coeff[i][j] = roi.mean()
        print(f"'{image.split('/')[1].replace('.png', '')}': np.array(")
        print(f"    {np.array2string(digit_coeff, precision=3, suppress_small=True, separator=', ')}")
        print("),")
        # cv2.imshow("cropped", img_cropped)
        # cv2.waitKey(0)
    print("}")


if __name__ == "__main__":
    main()
