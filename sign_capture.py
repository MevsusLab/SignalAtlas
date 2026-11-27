from collections import deque
from concurrent.futures import ThreadPoolExecutor
import time

import cv2

from capture_worker import CAMERA_STALL_TIMEOUT, ProcessCaptureWorker, open_camera
from sign_engine import CLIP_FRAMES, SignModel, install_assets, prepare_frame
from video_capture import _packet, _preview


SAMPLE_PERIOD = 1 / 25
PREDICTION_PERIOD = .45
PREVIEW_PERIOD = 1 / 20


def _sign_process(connection, stop, _duration, _preparation, install_only):
    camera = None
    reason, error = 'stopped', ''
    try:
        if install_only:
            def progress(text):
                _packet(connection, phase='sign model download', started=download_started, updates=[text])

            download_started = time.perf_counter()
            progress('Загрузка Easy_sign с GitHub…')
            install_assets(stop.is_set, progress)
        if stop.is_set():
            return
        _packet(connection, phase='model initialization', updates=['Проверка модели РЖЯ…'])
        model = SignModel()
        if install_only:
            reason = 'installed'
            return
        if stop.is_set():
            return
        _packet(connection, phase='camera opening', updates=['Открытие камеры…'])
        camera = open_camera(stop.is_set)
        if camera is None:
            return
        _packet(connection, phase='camera read')
        _stream(connection, stop, camera, model)
    except InterruptedError:
        pass
    except Exception as exc:
        if not stop.is_set():
            reason, error = 'error', str(exc) or type(exc).__name__
    finally:
        if camera is not None:
            camera.release()
        _packet(connection, done=True, error=error, reason=reason)
        connection.close()


def _stream(connection, stop, camera, model):
    window = deque(maxlen=CLIP_FRAMES)
    future = None
    last_frame = time.perf_counter()
    next_sample = next_prediction = next_preview = 0.
    submitted_at = 0.
    discard_prediction = False
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix='sign-inference') as executor:
        while not stop.is_set():
            ok, image = camera.read()
            now = time.perf_counter()
            if now - last_frame > CAMERA_STALL_TIMEOUT:
                raise TimeoutError('Камера перестала передавать кадры.')
            if not ok or image is None or not image.size:
                stop.wait(.02)
                continue
            if now - last_frame > .25:
                window.clear()
                discard_prediction = True
            last_frame = now
            collect = now >= next_sample
            preview = now >= next_preview
            if collect or preview:
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            if collect:
                window.append((now, prepare_frame(rgb)))
                next_sample = max(next_sample + SAMPLE_PERIOD, now + SAMPLE_PERIOD / 2)

            predictions = []
            if future is not None:
                if future.done():
                    guess = future.result()
                    if not discard_prediction and now - submitted_at <= 2.5:
                        predictions.append(guess)
                    future = None
                elif now - submitted_at > 12:
                    raise TimeoutError('Модель РЖЯ перестала отвечать.')

            full_window = len(window) == CLIP_FRAMES
            ready = full_window and window[-1][0] - window[0][0] <= 2.1
            if ready and future is None and now >= next_prediction:
                future = executor.submit(model.predict, [frame for _, frame in window])
                submitted_at = now
                next_prediction = now + PREDICTION_PERIOD
                discard_prediction = False
            latest = None
            if preview:
                latest = {'image': _preview(rgb), 'ready': ready, 'low_fps': full_window and not ready}
                next_preview = now + PREVIEW_PERIOD
            if latest is not None or predictions:
                _packet(connection, latest=latest, samples=predictions, phase='camera read')


class SignCaptureWorker(ProcessCaptureWorker):
    def __init__(self, install_only=False, parent=None):
        super().__init__(None, parent=parent, process_target=_sign_process, process_args=(install_only,))
