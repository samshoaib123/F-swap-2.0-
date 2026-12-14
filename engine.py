import os
import cv2
import numpy as np

cv2.setNumThreads(1)
detector = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
models = None

def decode(data):
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError
    ratio = min(1, 960 / max(img.shape[:2]))
    return cv2.resize(img, None, fx=ratio, fy=ratio, interpolation=cv2.INTER_AREA)

def locate(img):
    gray = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    faces = detector.detectMultiScale(gray, 1.1, 6, minSize=(64, 64))
    if len(faces) != 1:
        raise ValueError
    return tuple(map(int, faces[0]))

def swap_faces(source, target):
    global models
    a, b = decode(source), decode(target)
    if os.getenv("MODEL_PATH"):
        if models is None:
            from insightface.app import FaceAnalysis
            from insightface.model_zoo import get_model
            providers = ["CPUExecutionProvider"]
            fa = FaceAnalysis(name="buffalo_l", providers=providers,
                              allowed_modules=["detection", "recognition"])
            fa.prepare(ctx_id=-1, det_size=(640, 640))
            models = fa, get_model(os.environ["MODEL_PATH"], providers=providers)
        fa, swapper = models
        src, dst = fa.get(a), fa.get(b)
        if len(src) != 1 or len(dst) != 1:
            raise ValueError
        result = swapper.get(b, dst[0], src[0], paste_back=True)
    else:
        x, y, w, h = locate(a)
        X, Y, W, H = locate(b)
        patch = cv2.resize(a[y:y+h, x:x+w], (W, H))
        mask = np.zeros((H, W), np.uint8)
        cv2.ellipse(mask, (W//2, H//2), (int(W*.37), int(H*.45)), 0, 0, 360, 255, -1)
        result = cv2.seamlessClone(patch, b, mask, (X+W//2, Y+H//2), cv2.NORMAL_CLONE)
    ok, data = cv2.imencode(".jpg", result, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if not ok:
        raise ValueError
    return data.tobytes()
