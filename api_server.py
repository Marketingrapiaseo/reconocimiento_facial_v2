from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import cv2
import numpy as np
import base64
from src.system_manager import FacialRecognitionSystem # Tu clase actual

app = FastAPI()
system = FacialRecognitionSystem() # Carga los modelos de IA

# Permite que el HTML de GitHub se comunique con tu PC
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.post("/validar_captura")
async def validar(data: dict):
    # Convertir base64 del HTML a imagen de OpenCV
    header, encoded = data['image'].split(",", 1)
    nparr = np.frombuffer(base64.b64decode(encoded), np.uint8)
    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    # Detectar rostro con tu motor actual
    faces = system.detector.get(frame)
    
    if not faces:
        return {"status": "error", "message": "No se detecta rostro. Por favor, acérquese."}
    
    # Aquí puedes validar si el rostro está centrado
    return {"status": "ok", "message": "¡Foto perfecta para el préstamo!"}