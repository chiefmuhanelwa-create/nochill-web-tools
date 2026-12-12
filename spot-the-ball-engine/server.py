"""Board + engine on one local server: uvicorn server:app --port 8000, then open http://localhost:8000"""
import hashlib, json, os
import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from src import service
from src.config import ROOT, DATA

BOARD = os.path.join(os.path.dirname(ROOT), 'spot-the-ball')
app = FastAPI(title='Spot the Ball engine')
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])
_images = {}
_db = json.load(open(os.path.join(DATA, 'rounds_db.json'))) if os.path.exists(os.path.join(DATA, 'rounds_db.json')) else {}


@app.get('/api/health')
def health():
    return {'ok': True, 'rounds': len(_db.get('rounds', [])), 'badge': _db.get('badge')}


@app.post('/api/upload')
async def upload(image: UploadFile = File(...)):
    data = await image.read()
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, 'Not an image')
    key = hashlib.sha1(data).hexdigest()[:16]
    # Keep only the latest few images in memory; taps re-run predictions on the same one.
    if len(_images) > 8:
        _images.pop(next(iter(_images)))
    _images[key] = img
    return {'id': key, 'width': img.shape[1], 'height': img.shape[0]}


@app.post('/api/predict')
def predict(id: str = Form(...), heads: str = Form(''), tickets: int = Form(5), vlines: str = Form('')):
    if id not in _images:
        raise HTTPException(404, 'Image not uploaded')
    h = json.loads(heads) if heads else None
    v = json.loads(vlines) if vlines else None
    return service.predict(_images[id], h or None, tickets, _db, v or None)


app.mount('/', StaticFiles(directory=BOARD, html=True), name='board')
