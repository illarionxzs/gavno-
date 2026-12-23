"""Нейросетевой чтец кода страны с евро-полосы.

Зачем: код на полосе занимает 10-20% ширины знака, на типичном фото это
10-30 пикселей. Общий OCR (RapidOCR) на таких глифах ломается, а маленькая
CNN, обученная на синтетике, читает их заметно устойчивее.

Модель: ``models/strip_code/model.pt`` (обучается
``tools/train_strip_classifier.py``). Вход — серая полоса 64x160 (W x H),
выход — один из кодов из ``recognition/europe/formats.py``.

Если torch или модель недоступны, модуль просто говорит «не могу» —
``read_strip_code`` откатывается на обычный OCR.
"""

from pathlib import Path

import numpy as np

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = ROOT / "models" / "strip_code" / "model.pt"

INPUT_W, INPUT_H = 96, 40

# Код на полосе всегда внизу — берём нижние 45%, как и при обучении.
BOTTOM_RATIO = 0.45

# Ниже этого максимума вероятности считаем, что модель не уверена.
# Порог высокий осознанно: сеть используется только как ДОПОЛНИТЕЛЬНЫЙ
# чтец, когда обычный OCR полосу не осилил. Лучше промолчать, чем
# подменить страну.
MIN_CONFIDENCE = 0.85

# Минимальный отрыв от второго класса.
MIN_MARGIN = 0.30


def _build_net(num_classes):
    """Та же архитектура, что и в tools/train_strip_classifier.py."""
    import torch
    from torch import nn

    class StripNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.features = nn.Sequential(
                nn.Conv2d(1, 16, 3, stride=2, padding=1),
                nn.BatchNorm2d(16),
                nn.ReLU(inplace=True),
                nn.Conv2d(16, 32, 3, stride=2, padding=1),
                nn.BatchNorm2d(32),
                nn.ReLU(inplace=True),
                nn.Conv2d(32, 64, 3, stride=2, padding=1),
                nn.BatchNorm2d(64),
                nn.ReLU(inplace=True),
                nn.Conv2d(64, 96, 3, stride=2, padding=1),
                nn.BatchNorm2d(96),
                nn.ReLU(inplace=True),
                nn.AdaptiveAvgPool2d(1),
            )
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Dropout(0.2),
                nn.Linear(96, num_classes),
            )

        def forward(self, x):
            return self.classifier(self.features(x))

    return StripNet()


class StripCodeNet:
    """Ленивая обёртка над моделью: грузится при первом использовании."""

    def __init__(self, model_path=DEFAULT_MODEL):
        self.model_path = Path(model_path)
        self._model = None
        self._labels = None
        self._failed = False

    # ------------------------------------------------------------------

    def available(self):
        return self.model_path.exists() and cv2 is not None

    def _load(self):
        if self._model is not None or self._failed:
            return self._model is not None

        if not self.available():
            self._failed = True
            return False

        try:
            import torch
        except ImportError:
            self._failed = True
            return False

        try:
            payload = torch.load(self.model_path, map_location="cpu", weights_only=False)
            labels = payload["labels"]
            model = _build_net(len(labels))
            model.load_state_dict(payload["state_dict"])
            model.eval()
        except Exception:
            self._failed = True
            return False

        self._model = model
        self._labels = labels
        return True

    # ------------------------------------------------------------------

    def predict(self, strip_bgr):
        """Возвращает ``(code, probability)`` или ``(None, 0.0)``."""
        if strip_bgr is None or getattr(strip_bgr, "size", 0) == 0:
            return None, 0.0

        if not self._load():
            return None, 0.0

        import torch

        if strip_bgr.ndim == 3:
            gray = cv2.cvtColor(strip_bgr, cv2.COLOR_BGR2GRAY)
        else:
            gray = strip_bgr

        height = gray.shape[0]
        top = int(height * (1.0 - BOTTOM_RATIO))
        gray = gray[top:height, :]

        gray = cv2.GaussianBlur(gray, (3, 3), 0)
        _, gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        gray = cv2.resize(gray, (INPUT_W, INPUT_H), interpolation=cv2.INTER_AREA)
        array = gray.astype(np.float32) / 255.0
        array = (array - 0.5) / 0.5
        tensor = torch.from_numpy(array)[None, None, :, :]

        with torch.no_grad():
            logits = self._model(tensor)
            probabilities = torch.softmax(logits, dim=1)[0]

        best = int(torch.argmax(probabilities))
        best_probability = float(probabilities[best])

        second = float(torch.topk(probabilities, 2).values[1]) if len(probabilities) > 1 else 0.0

        if best_probability < MIN_CONFIDENCE:
            return None, best_probability

        if best_probability - second < MIN_MARGIN:
            return None, best_probability

        return self._labels[best], best_probability


# Один экземпляр на процесс: модель грузится один раз.
DEFAULT_READER = StripCodeNet()
