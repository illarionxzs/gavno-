import cv2
import numpy as np


class PlateBackgroundDetector:

    # Порог доли пикселей, после которого цвет считаем основным.
    COLOR_THRESHOLD = 0.25
    WHITE_THRESHOLD = 0.40
    BLACK_THRESHOLD = 0.55

    def detect(self, plate_image):
        """
        Определяет основной цвет фона номерного знака.

        Parameters
        ----------
        plate_image : numpy.ndarray
            Изображение номера в формате OpenCV (BGR).

        Returns
        -------
        dict
            Например:
            {
                "color": "red",
                "confidence": 0.91,
            }

        Поддерживаемые цвета: red, yellow, green, blue, white, black, unknown.
        """

        if plate_image is None or plate_image.size == 0:
            return {"color": "unknown", "confidence": 0.0}

        # --------------------------------------------------
        # 1. Немного уменьшаем влияние краёв номера
        # --------------------------------------------------

        height, width = plate_image.shape[:2]

        if height < 5 or width < 5:
            return {"color": "unknown", "confidence": 0.0}

        margin_x = int(width * 0.10)
        margin_y = int(height * 0.15)

        if margin_x * 2 >= width:
            margin_x = 0

        if margin_y * 2 >= height:
            margin_y = 0

        roi = plate_image[
            margin_y:height - margin_y,
            margin_x:width - margin_x,
        ]

        if roi.size == 0:
            roi = plate_image

        # --------------------------------------------------
        # 2. BGR -> HSV
        # --------------------------------------------------

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

        kernel = np.ones((3, 3), np.uint8)

        def ratio(lower, upper, morphology=True):
            mask = cv2.inRange(hsv, np.array(lower), np.array(upper))
            if morphology:
                mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
                mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
            total = mask.size
            if not total:
                return 0.0
            return cv2.countNonZero(mask) / total

        # Красный в HSV живёт около 0° и около 180° — нужны две области.
        red_ratio = ratio((0, 70, 40), (10, 255, 255)) + ratio((170, 70, 40), (179, 255, 255))

        # --------------------------------------------------
        # 3. Красный — исторически первый и самый важный:
        #    по нему белорусский классификатор отличает консульские номера.
        # --------------------------------------------------

        if red_ratio >= self.COLOR_THRESHOLD:
            return {
                "color": "red",
                "confidence": round(min(1.0, red_ratio / 0.60), 3),
            }

        # --------------------------------------------------
        # 4. Остальные цвета фона
        # --------------------------------------------------

        colors = {
            "yellow": ratio((18, 80, 80), (38, 255, 255)),
            "green": ratio((40, 60, 40), (90, 255, 255)),
            "blue": ratio((95, 70, 40), (135, 255, 255)),
        }

        best_color = max(colors, key=colors.get)
        best_ratio = colors[best_color]

        if best_ratio >= self.COLOR_THRESHOLD:
            return {
                "color": best_color,
                "confidence": round(min(1.0, best_ratio / 0.60), 3),
            }

        # --------------------------------------------------
        # 5. Белый фон: высокая яркость + низкая насыщенность
        # --------------------------------------------------

        saturation = hsv[:, :, 1]
        value = hsv[:, :, 2]

        white_mask = (saturation < 50) & (value > 140)
        white_ratio = float(np.count_nonzero(white_mask)) / white_mask.size

        if white_ratio >= self.WHITE_THRESHOLD:
            return {
                "color": "white",
                "confidence": round(min(1.0, white_ratio / 0.80), 3),
            }

        # --------------------------------------------------
        # 6. Чёрный фон (военные, ретро, дипломатические LT/EE)
        # --------------------------------------------------

        black_ratio = ratio((0, 0, 0), (180, 255, 60))

        if black_ratio >= self.BLACK_THRESHOLD:
            return {
                "color": "black",
                "confidence": round(min(1.0, black_ratio / 0.85), 3),
            }

        # --------------------------------------------------
        # 7. Ничего уверенно определить не удалось
        # --------------------------------------------------

        return {"color": "unknown", "confidence": 0.0}
