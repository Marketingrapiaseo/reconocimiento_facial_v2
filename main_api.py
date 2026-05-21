from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import base64
import cv2
import numpy as np
from src.system_manager import FacialRecognitionSystem

app = FastAPI()

# Permitir que tu HTML acceda a la API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inicializar solo el motor de IA, sin la ventana de escritorio
print("Iniciando Motor de IA para Web...")
system = FacialRecognitionSystem()

@app.post("/validar_rostro")
async def validar_rostro(data: dict):
    try:
        # Decodificar la foto que viene del HTML
        header, encoded = data['image'].split(",", 1)
        nparr = np.frombuffer(base64.b64decode(encoded), np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        # Detectar rostros
        faces = system.detector.get(frame)
        
        if not faces:
            return {"status": "error", "message": "No se ve tu rostro"}
        
        # Si encuentra al menos uno, damos el OK
        return {"status": "ok", "message": "Rostro detectado correctamente"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)