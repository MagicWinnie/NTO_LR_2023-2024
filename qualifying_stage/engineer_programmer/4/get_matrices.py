import string
import cv2
import numpy as np
from PIL import ImageFont, ImageDraw, Image


def main():
    HEIGHT = 128
    WIDTH = 64
    CHAR_CROPPED_HEIGHT = 50
    NUM_ROWS = 10
    NUM_COLS = 5

    ALPHABET = string.ascii_uppercase + string.digits.replace("0", "")
    print(f"ALPHABET = {{")
    for char in ALPHABET:
        img = np.ones((HEIGHT, HEIGHT), np.uint8) * 255
        img_pil = Image.fromarray(img)

        font = ImageFont.truetype("Times_New_Roman.ttf", 81)
        draw = ImageDraw.Draw(img_pil)
        draw.text((WIDTH // 2, 0), char, font=font, fill=0)
        img = np.array(img_pil)

        r = HEIGHT / img.shape[0]
        img = cv2.resize(img, (int(img.shape[1] * r), HEIGHT))

        # cv2.imshow("img", img)
        # cv2.waitKey(0)

        img = cv2.bitwise_not(img)
        contours, _ = cv2.findContours(img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boundRect = cv2.boundingRect(contours[0])

        rectX = boundRect[0]
        rectY = boundRect[1]
        rectWidth = boundRect[2]
        rectHeight = boundRect[3]

        # crop the char
        cropped = img[rectY : rectY + rectHeight, rectX : rectX + rectWidth]
        # r = CHAR_CROPPED_HEIGHT / cropped.shape[0]
        # cropped = cv2.resize(cropped, (int(cropped.shape[1] * r), CHAR_CROPPED_HEIGHT))
        # cv2.imshow("cropped", cropped)
        # cv2.waitKey(0)
        # add padding to have constant width
        # cropped = cv2.copyMakeBorder(
        #     cropped,
        #     0,
        #     0,
        #     max((WIDTH - rectWidth) // 2, 0),
        #     max((WIDTH - rectWidth) // 2, 0),
        #     cv2.BORDER_CONSTANT,
        #     value=0,
        # )
        # resize so everything is one size
        cropped = cv2.resize(cropped, (WIDTH, CHAR_CROPPED_HEIGHT))
        cv2.imshow("cropped", cropped)
        cv2.waitKey(0)

        # calculate matrix of coefficients of blocks
        char_coeff = np.zeros((NUM_ROWS, NUM_COLS))
        for i in range(0, NUM_ROWS):
            for j in range(0, NUM_COLS):
                roi = cropped[
                    i * CHAR_CROPPED_HEIGHT // NUM_ROWS : i * CHAR_CROPPED_HEIGHT // NUM_ROWS
                    + CHAR_CROPPED_HEIGHT // NUM_ROWS,
                    j * WIDTH // NUM_COLS : j * WIDTH // NUM_COLS + WIDTH // NUM_COLS,
                ]
                char_coeff[i][j] = roi.mean()

        print(f"'{char}': np.array(")
        print(f"    {np.array2string(char_coeff, precision=3, suppress_small=True, separator=', ')}")
        print("),")
        # cv2.imshow("cropped", cropped)
        # cv2.waitKey(0)
    print("}")


if __name__ == "__main__":
    main()
