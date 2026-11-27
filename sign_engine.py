from hashlib import file_digest, sha256
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic
from urllib.request import urlopen

import cv2
import numpy as np


MODEL_DIR = Path(__file__).resolve().parent / 'models' / 'easy_sign'
SOURCE = 'https://raw.githubusercontent.com/ai-forever/easy_sign/b1be3c089407acb128f75ed335a68f94851f0906/'
ASSETS = {
    'S3D.onnx': (38_759_623, '860ecb5e5aff91b4709016c2dc4f5744eea53e024f80c0b3b8f0f916f6bdb949'),
    'RSL_class_list.txt': (31_824, '390e90884aeac96c03ef6db87754ea62cb15b4a5b58f3659a5a900153e97f672'),
}
FRAME_SIZE = 224
CLIP_FRAMES = 32
CLASS_COUNT = 1599  # 1598 signs and the background class


def assets_present(directory=MODEL_DIR):
    try:
        return all((directory / name).stat().st_size == size for name, (size, _) in ASSETS.items())
    except OSError:
        return False


def _verified(path, size, digest):
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest() == digest


def install_assets(cancelled, progress, directory=MODEL_DIR):
    directory.mkdir(parents=True, exist_ok=True)
    for name, (size, digest) in ASSETS.items():
        if cancelled():
            raise InterruptedError
        destination = directory / name
        if _verified(destination, size, digest):
            continue
        temporary = None
        deadline = monotonic() + 180
        try:
            with urlopen(SOURCE + name, timeout=15) as response, NamedTemporaryFile(
                dir=directory, suffix='.part', delete=False
            ) as output:
                temporary = Path(output.name)
                checksum, received, last_percent = sha256(), 0, -10
                last_update = monotonic()
                while True:
                    if cancelled():
                        raise InterruptedError
                    if monotonic() > deadline:
                        raise TimeoutError('Загрузка модели заняла слишком много времени.')
                    data = response.read(256 * 1024)
                    if not data:
                        break
                    received += len(data)
                    if received > size:
                        raise ValueError('Размер загруженного файла модели отличается от ожидаемого.')
                    output.write(data)
                    checksum.update(data)
                    percent = int(100 * received / size)
                    now = monotonic()
                    if name == 'S3D.onnx' and (percent >= last_percent + 10 or now - last_update >= 3):
                        progress(f'Загрузка модели: {percent}%')
                        last_percent, last_update = percent, now
            if received != size or checksum.hexdigest() != digest:
                raise ValueError('Скачанный файл модели не прошёл проверку SHA-256.')
            if cancelled():
                raise InterruptedError
            temporary.replace(destination)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


class SignModel:
    def __init__(self, directory=MODEL_DIR):
        for filename, (size, digest) in ASSETS.items():
            if not _verified(directory / filename, size, digest):
                raise ValueError('Файлы модели отсутствуют или повреждены. Нажмите «Загрузить модель».')
        try:
            import onnxruntime as ort
        except ImportError as exc:
            raise RuntimeError('ONNX Runtime недоступен. Установите зависимости из requirements.txt.') from exc

        labels = {}
        for line in (directory / 'RSL_class_list.txt').read_text(encoding='utf-8-sig').splitlines():
            if line.strip():
                index, label = line.split('\t', 1)
                labels[int(index)] = label.strip()
        if set(labels) != set(range(CLASS_COUNT)) or not all(labels.values()) or labels[14] != 'no':
            raise ValueError('Словарь меток не соответствует модели РЖЯ.')
        self.labels = labels
        options = ort.SessionOptions()
        options.intra_op_num_threads = min(4, os.cpu_count() or 1)
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(directory / 'S3D.onnx'), options,
                                            providers=['CPUExecutionProvider'])
        self.input_name = self.session.get_inputs()[0].name

    def predict(self, rgb_frames):
        frames = np.stack(rgb_frames)
        if frames.shape != (CLIP_FRAMES, FRAME_SIZE, FRAME_SIZE, 3):
            raise ValueError('Модель ожидает 32 RGB-кадра размером 224 × 224.')
        clip = np.ascontiguousarray(frames.transpose(3, 0, 1, 2)[None], dtype=np.float32) / 255
        logits, = self.session.run(None, {self.input_name: clip})
        logits = logits.reshape(-1)
        if logits.size != CLASS_COUNT or not np.isfinite(logits).all():
            raise ValueError('Модель вернула некорректный вектор оценок.')
        scores = np.exp(logits - logits.max())
        scores /= scores.sum()
        best = int(scores.argmax())
        score = float(scores[best])
        scores[best] = 0
        label = None if self.labels[best] == 'no' else self.labels[best]
        return label, score, score - float(scores.max())


def prepare_frame(rgb):
    return cv2.resize(rgb, (FRAME_SIZE, FRAME_SIZE), interpolation=cv2.INTER_AREA)


class SignStabilizer:
    """Accept a new suggestion after matching windows and rearm on a pause."""

    def __init__(self):
        self.current = self.emitted = None
        self.matches = self.idle = 0

    def update(self, label, score, margin):
        if not label or score < .55 or margin < .12:
            self.current, self.matches = None, 0
            self.idle += 1
            if self.idle >= 2:
                self.emitted = None
            return None
        self.idle = 0
        self.matches = self.matches + 1 if self.current == label else 1
        self.current = label
        if self.matches >= 2 and label != self.emitted:
            self.emitted = label
            return label, score
        return None
