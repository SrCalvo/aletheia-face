# Aletheia Face (`aletheia-face`)

> *Alétheia* (del griego ἀλήθεια): desocultamiento, quitar el velo a lo falso.

**Aletheia Face** es una biblioteca open source y multiplataforma para la detección de suplantación facial (**Face Anti-Spoofing / Liveness Detection**) mediante visión por computadora, detección de objetos, análisis de texturas y seguimiento de movimiento.

Su responsabilidad termina al entregar el veredicto de prueba de vida (`LIVE`, `SPOOF`, `UNCERTAIN`) y la evidencia. La autenticación, comparación de identidad y autorización quedan completamente a criterio del desarrollador que la integre.

## Alcance del proyecto

**Incluido:**
- Detección de presencia humana real frente a la cámara.
- Análisis de ataques de presentación (fotografías impresas, pantallas, máscaras).
- Retos activos opcionales (parpadeo, giro de cabeza).
- Captura de evidencia y entrega de veredicto (`LIVE`, `SPOOF`, `UNCERTAIN`).

**Fuera del alcance:**
- Reconocimiento facial o comparación contra documentos oficiales.
- Autenticación de usuarios, sesiones o control de acceso.

## Modos de ejecución
1. **Local:** Captura y análisis ejecutados directamente en el dispositivo (ONNX Runtime / OpenCV).
2. **Híbrido:** Captura en el cliente y análisis PAD en tu propio servidor.

## Contrato de respuesta
```json
{
  "sessionId": "session_123",
  "status": "completed",
  "liveness": {
    "result": "LIVE",
    "score": 0.96,
    "metrics": {
      "textureScore": 0.94,
      "motionScore": 0.98,
      "faceDetected": true
    }
  }
}
```

## Licencia
Distribuido bajo la licencia **MIT**. Consulta el archivo `LICENSE` para más información.
