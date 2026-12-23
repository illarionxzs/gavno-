"""Генерация синтетического датасета для чтеца кода на евро-полосе.

Полоса — это синий прямоугольник с 12 жёлтыми звёздами и кодом страны
внизу. Рендерим её разными шрифтами, цветами и размерами, а потом
портим так, как это делает реальная съёмка: поворот, перспектива,
расфокус, шум, JPEG, перекрытие рамкой, низкое разрешение.

Запуск:

    .venv\\Scripts\\python.exe tools\\make_strip_dataset.py --samples 350

Результат: data/strip_dataset.npz (X: uint8 [N,64,160], y: int64 [N])
и data/strip_classes.json.
"""

import argparse
import io
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from recognition.europe.formats import STRIP_CODES  # noqa: E402

FONTS = [
    r"C:\Windows\Fonts\ARIALNB.TTF",
    r"C:\Windows\Fonts\ARIALN.TTF",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\tahomabd.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\calibrib.ttf",
    r"C:\Windows\Fonts\verdanab.ttf",
    r"C:\Windows\Fonts\trebucbd.ttf",
    r"C:\Windows\Fonts\impact.ttf",
    r"C:\Windows\Fonts\courbd.ttf",
]

# Размер рендера и размер, который видит сеть.
RENDER_W, RENDER_H = 96, 240
TARGET_W, TARGET_H = 96, 40

# Код на полосе всегда внизу: берём нижние 38% — так текст крупнее,
# а звёзды и поле знака не мешают.
BOTTOM_RATIO = 0.45

LABELS = sorted(STRIP_CODES.keys())


def _font(rng, size):
    for _ in range(4):
        path = rng.choice(FONTS)
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _background(rng):
    return (
        rng.randint(0, 12),
        rng.randint(32, 70),
        rng.randint(115, 170),
    )


def _render(label, rng):
    """Полоса + кусок самого знака справа: на реальных кропах она не одна."""
    band_w = int(RENDER_W * rng.uniform(0.55, 1.0))
    plate_color = rng.choice([(245, 245, 245), (240, 198, 40), (232, 232, 232)])

    image = Image.new("RGB", (RENDER_W, RENDER_H), plate_color)
    band = Image.new("RGB", (band_w, RENDER_H), _background(rng))
    draw = ImageDraw.Draw(band)

    # Тонкая светлая рамка по краю полосы.
    draw.rectangle(
        [0, 0, band_w - 1, RENDER_H - 1],
        outline=(225, 225, 225),
        width=rng.choice([1, 2]),
    )

    # 12 звёзд по кругу.
    cx, cy = band_w / 2, RENDER_H * 0.33
    radius = band_w * rng.uniform(0.22, 0.28)
    star_r = max(1, int(band_w * rng.uniform(0.020, 0.032)))
    for index in range(12):
        angle = math.radians(index * 30 - 90)
        x = int(cx + radius * math.cos(angle))
        y = int(cy + radius * math.sin(angle))
        draw.ellipse(
            [x - star_r, y - star_r, x + star_r, y + star_r],
            fill=(255, rng.randint(190, 220), 0),
        )

    # Код страны внизу.
    size = int(RENDER_H * rng.uniform(0.10, 0.17))

    while size > 5:
        font = _font(rng, size)
        box = draw.textbbox((0, 0), label, font=font)
        if box[2] - box[0] <= band_w * 0.78:
            break
        size -= 1

    box = draw.textbbox((0, 0), label, font=font)
    text_w = box[2] - box[0]
    text_h = box[3] - box[1]
    x = (band_w - text_w) / 2 - box[0] + rng.uniform(-3, 3)
    y = RENDER_H * rng.uniform(0.80, 0.90) - text_h / 2 - box[1]

    draw.text((x, y), label, font=font, fill=(245, 245, 245))

    image.paste(band, (0, 0))

    # Тонкая светлая полоска между полосой и полем знака.
    if band_w < RENDER_W - 2:
        draw = ImageDraw.Draw(image)
        draw.rectangle([band_w - 1, 0, band_w, RENDER_H], fill=(235, 235, 235))

    return image

def _perspective(image, rng):
    if rng.random() > 0.6:
        return image

    width, height = image.size
    depth = rng.uniform(0.01, 0.06)

    # QUAD ждёт углы в порядке NW, SW, SE, NE — иначе картинка
    # заворачивается на 90 градусов.
    data = [
        rng.uniform(0, depth) * width, rng.uniform(0, depth) * height,
        rng.uniform(0, depth) * width, height - rng.uniform(0, depth) * height,
        width - rng.uniform(0, depth) * width, height - rng.uniform(0, depth) * height,
        width - rng.uniform(0, depth) * width, rng.uniform(0, depth) * height,
    ]
    return image.transform((width, height), Image.QUAD, data)


def _occlude(image, rng):
    if rng.random() > 0.28:
        return image

    draw = ImageDraw.Draw(image)
    width, height = image.size

    # Рамка дилера / палец / грязь — обычно снизу или сбоку.
    kind = rng.random()
    if kind < 0.55:
        h = int(height * rng.uniform(0.10, 0.35))
        y = height - h if rng.random() < 0.8 else 0
        draw.rectangle([0, y, width, y + h], fill=(30, 30, 30))
    elif kind < 0.85:
        w = int(width * rng.uniform(0.15, 0.45))
        x = 0 if rng.random() < 0.5 else width - w
        draw.rectangle([x, 0, x + w, height], fill=(40, 40, 40))
    else:
        w = int(width * rng.uniform(0.15, 0.35))
        h = int(height * rng.uniform(0.10, 0.25))
        x = rng.randint(0, max(1, width - w))
        y = rng.randint(int(height * 0.55), max(int(height * 0.55) + 1, height - h))
        draw.rectangle([x, y, x + w, y + h], fill=(235, 235, 235))

    return image


def _degrade(image, rng):
    width, height = image.size

    # Поворот.
    if rng.random() < 0.8:
        image = image.rotate(
            rng.uniform(-8, 8),
            resample=Image.BICUBIC,
            expand=False,
            fillcolor=_background(rng),
        )

    image = _perspective(image, rng)
    image = _occlude(image, rng)

    # Низкое разрешение: уменьшаем и возвращаем обратно.
    scale = rng.uniform(0.45, 1.0)
    small = image.resize(
        (max(8, int(width * scale)), max(8, int(height * scale))),
        Image.BILINEAR,
    )
    image = small.resize((width, height), rng.choice([Image.BILINEAR, Image.BICUBIC]))

    if rng.random() < 0.55:
        image = image.filter(ImageFilter.GaussianBlur(rng.uniform(0.2, 1.3)))

    if rng.random() < 0.5:
        image = ImageEnhance.Brightness(image).enhance(rng.uniform(0.80, 1.25))
    if rng.random() < 0.5:
        image = ImageEnhance.Contrast(image).enhance(rng.uniform(0.7, 1.4))

    array = np.asarray(image, dtype=np.float32)
    if rng.random() < 0.7:
        array += np.random.normal(0, rng.uniform(2, 12), array.shape)

    image = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8))

    # JPEG-артефакты.
    if rng.random() < 0.7:
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=rng.randint(20, 80))
        buffer.seek(0)
        image = Image.open(buffer).convert("RGB")

    return image


def _to_tensor(image):
    width, height = image.size
    top = int(height * (1.0 - BOTTOM_RATIO))
    image = image.crop((0, top, width, height)).convert("L")

    # Otsu: белый текст на тёмном фоне. Так модель не зависит от того,
    # насколько синяя полоса и как её вытянула камера.
    array = np.asarray(image, dtype=np.uint8)
    array = cv2.GaussianBlur(array, (3, 3), 0)
    _, array = cv2.threshold(array, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    array = cv2.resize(array, (TARGET_W, TARGET_H), interpolation=cv2.INTER_AREA)
    return array


def build(samples_per_class, seed=1234):
    rng = random.Random(seed)
    np.random.seed(seed)

    features = []
    targets = []

    for label_index, label in enumerate(LABELS):
        for _ in range(samples_per_class):
            image = _render(label, rng)
            image = _degrade(image, rng)
            features.append(_to_tensor(image))
            targets.append(label_index)

    return (
        np.stack(features).astype(np.uint8),
        np.array(targets, dtype=np.int64),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=350, help="кадров на класс")
    parser.add_argument("--out", default=str(ROOT / "data" / "strip_dataset.npz"))
    args = parser.parse_args()

    x, y = build(args.samples)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, x=x, y=y)

    classes_path = out.with_name("strip_classes.json")
    classes_path.write_text(
        json.dumps({"labels": LABELS}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"классов: {len(LABELS)}, кадров: {len(x)}")
    print(f"сохранено: {out}")
    print(f"классы: {classes_path}")


if __name__ == "__main__":
    main()
