"""Обучение маленькой CNN, которая читает код страны с евро-полосы.

Вход: серая полоса 64x160 (W x H), выход: один из 48 кодов (A, B, D, EST, …).

Запуск:

    .venv\\Scripts\\python.exe tools\\train_strip_classifier.py --epochs 12

Результат: models/strip_code/model.pt (+ strip_classes.json).
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parents[1]


class StripNet(nn.Module):
    def __init__(self, num_classes):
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


def load_dataset(path):
    data = np.load(path)
    x = data["x"].astype(np.float32) / 255.0
    y = data["y"].astype(np.int64)

    # (N, H, W) -> (N, 1, H, W), нормализация в [-1, 1]
    x = (x - 0.5) / 0.5
    x = x[:, None, :, :]
    return torch.from_numpy(x), torch.from_numpy(y)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default=str(ROOT / "data" / "strip_dataset.npz"))
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch", type=int, default=128)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--val", type=float, default=0.15)
    parser.add_argument("--out", default=str(ROOT / "models" / "strip_code" / "model.pt"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    classes_path = Path(args.dataset).with_name("strip_classes.json")
    labels = json.loads(classes_path.read_text(encoding="utf-8"))["labels"]

    x, y = load_dataset(args.dataset)
    print(f"кадров: {len(x)}, классов: {len(labels)}, размер: {tuple(x.shape[1:])}")

    order = torch.randperm(len(x), generator=torch.Generator().manual_seed(args.seed))
    x, y = x[order], y[order]

    val_size = int(len(x) * args.val)
    x_val, y_val = x[:val_size], y[:val_size]
    x_train, y_train = x[val_size:], y[val_size:]

    train_loader = DataLoader(
        TensorDataset(x_train, y_train),
        batch_size=args.batch,
        shuffle=True,
        num_workers=0,
    )
    val_loader = DataLoader(TensorDataset(x_val, y_val), batch_size=256)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = StripNet(len(labels)).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    criterion = nn.CrossEntropyLoss()

    best_accuracy = 0.0
    best_state = None

    for epoch in range(1, args.epochs + 1):
        started = time.time()
        model.train()
        total_loss = 0.0
        correct = 0
        seen = 0

        for batch_x, batch_y in train_loader:
            batch_x, batch_y = batch_x.to(device), batch_y.to(device)

            optimizer.zero_grad()
            logits = model(batch_x)
            loss = criterion(logits, batch_y)
            loss.backward()
            optimizer.step()

            total_loss += loss.item() * len(batch_x)
            correct += (logits.argmax(1) == batch_y).sum().item()
            seen += len(batch_x)

        scheduler.step()

        model.eval()
        val_correct = 0
        val_seen = 0
        with torch.no_grad():
            for batch_x, batch_y in val_loader:
                batch_x, batch_y = batch_x.to(device), batch_y.to(device)
                logits = model(batch_x)
                val_correct += (logits.argmax(1) == batch_y).sum().item()
                val_seen += len(batch_x)

        train_accuracy = correct / max(1, seen)
        val_accuracy = val_correct / max(1, val_seen)
        elapsed = time.time() - started

        print(
            f"эпоха {epoch:02d}: loss {total_loss / max(1, seen):.3f} "
            f"train {train_accuracy:.3f} val {val_accuracy:.3f} ({elapsed:.1f} c)"
        )

        if val_accuracy > best_accuracy:
            best_accuracy = val_accuracy
            best_state = {key: value.clone() for key, value in model.state_dict().items()}

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": best_state,
            "labels": labels,
            "input": [64, 160],
            "val_accuracy": best_accuracy,
        },
        out,
    )
    out.with_name("strip_classes.json").write_text(
        json.dumps({"labels": labels}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"\nлучшая точность на валидации: {best_accuracy:.3f}")
    print(f"модель: {out}")


if __name__ == "__main__":
    main()
