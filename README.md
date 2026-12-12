# Aletheia Face (`aletheia-face`)

> *Alétheia* (del griego ἀλήθεια): desocultamiento, quitar el velo a lo falso.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Version](https://img.shields.io/badge/version-0.1.0-green.svg)](#)
[![Status](https://img.shields.io/badge/Status-Active--Development-orange.svg)](#)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688.svg)](https://fastapi.tiangolo.com/)

**Aletheia Face** es una biblioteca open source y monorrepositorio multiplataforma para la detección de suplantación facial (**Face Anti-Spoofing / Presentation Attack Detection - PAD**) mediante visión por computadora, análisis de texturas, frecuencia espectral y seguimiento de movimiento.

Su responsabilidad termina al entregar el veredicto de prueba de vida (`LIVE`, `SPOOF`, `UNCERTAIN`) y la evidencia asociada. La autenticación, comparación de identidad y autorización quedan completamente a criterio del desarrollador o sistema que la integre.

## 📚 Documentación

- [Configuración y perfiles](docs/CONFIGURATION.md)
- [Referencia de API](docs/API_REFERENCE.md)
- [Guías de integración multiplataforma](docs/INTEGRATION_GUIDES.md)
- [Arquitectura, procesamiento y ONNX](docs/ARCHITECTURE.md)

---

## 🏗️ Arquitectura del Monorrepositorio

| Directorio | Descripción |
| :--- | :--- |
| `packages/` | Módulos centrales (core, contratos TypeScript, detección de rostros, análisis de textura y movimiento, motor de evidencias y retos). |
| `sdk/` | SDK web de referencia en JavaScript; los directorios React, Angular, Vue, Android, iOS y Flutter están reservados para futuras implementaciones. |
| `server/` | Servidor de referencia en Python con **FastAPI** y motor de visión por computadora **OpenCV**. |
| `runtimes/` | Directorios reservados para adaptadores Web, ONNX Runtime, LiteRT / TensorFlow Lite, OpenCV y CoreML. |
| `examples/` | Aplicaciones de demostración (Vanilla Web, React, Angular). |
| `tests/` | Suite de pruebas unitarias y de integración automatizadas. |
| `docs/` | Documentación técnica, diagramas de secuencia y especificaciones del protocolo. |
| `infrastructure/` | Plantillas de despliegue y contenedores. |
| `integrations/` | Conectores para frameworks backend (Laravel, Node.js, etc.). |

---

## 🚀 Guía de Instalación y Ejecución

### 1. Requisitos Previos
- **Python 3.10+**
- **Git**

---

### 💻 Instalación y Servidor Backend

#### En **Windows** (PowerShell / CMD):
```powershell
# Ingresar a la raíz del repositorio
cd aletheia-face

# Crear entorno virtual en server/.venv
python -m venv server\.venv

# Activar entorno e instalar dependencias
.\server\.venv\Scripts\pip install -r server\requirements.txt

# (Opcional) Instalar dependencias de desarrollo para pruebas
.\server\.venv\Scripts\pip install -r server\requirements-dev.txt

# Iniciar servidor de desarrollo FastAPI (nota el prefijo .\ para PowerShell)
.\server\.venv\Scripts\python -m uvicorn api.main:app --reload --app-dir server --port 8000
```

#### En **Linux / macOS**:
```bash
# Crear entorno virtual
python3 -m venv server/.venv

# Activar entorno
source server/.venv/bin/activate

# Instalar dependencias
pip install -r server/requirements.txt
pip install -r server/requirements-dev.txt

# Iniciar servidor de desarrollo
python3 -m uvicorn api.main:app --reload --app-dir server --port 8000
```

El servidor estará escuchando en `http://localhost:8000`.

Para descargar el modelo YuNet oficial y activar el detector ONNX, ejecuta desde
la raíz del repositorio:

```bash
python scripts/download_models.py
```

El modelo se guarda en `server/models/` y se carga al iniciar el servidor.

---

### 🌐 Cliente Web Demo
El servidor FastAPI incluye un montaje estático automático para la demo web:
- Abre tu navegador en **`http://localhost:8000/`** para probar el flujo interactivo.
- O bien, abre directamente el archivo `examples/vanilla-web/index.html`.

---

### 📱 Integración con Android (vía ADB Reverse)
Para conectar una aplicación Android en desarrollo running en un dispositivo físico o emulador con el servidor local en tu PC:

1. Conecta tu dispositivo Android mediante USB y asegura que la depuración USB esté habilitada.
2. Redirige el puerto local `8000` del dispositivo hacia tu máquina host:
   ```bash
   adb reverse tcp:8000 tcp:8000
   ```
3. En tu aplicación Android, configura el endpoint de comunicación hacia `http://localhost:8000/api/v1/liveness/analyze`.

---

## 🧪 Pruebas Automatizadas

Para ejecutar las pruebas del backend con `pytest`:

**Windows:**
```powershell
server\.venv\Scripts\pytest tests/ -v
```

**Linux / macOS:**
```bash
server/.venv/bin/pytest tests/ -v
```

---

## 💻 Ejemplo de Uso del SDK en JavaScript

```javascript
import { AletheiaClient } from '/sdk/aletheia.js';

const client = new AletheiaClient({
  endpointUrl: 'http://localhost:8000/api/v1/liveness/analyze',
  frameCount: 6,
  intervalMs: 250,
  captureEvidence: true,
  showOvalGuide: true,
  modeProfile: 'active_challenges',
  activeChallenges: ['BLINK', 'TURN_LEFT']
});

const video = document.querySelector('video');
await client.startCamera(video);

try {
  const response = await client.captureAndAnalyze(video);
  console.log('Veredicto:', response.liveness.result); // 'LIVE', 'SPOOF', 'UNCERTAIN'
  console.log('Puntaje:', response.liveness.score);
} catch (error) {
  console.error('Error al analizar prueba de vida:', error);
} finally {
  client.stopCamera();
}
```

Consulta [las guías de integración](docs/INTEGRATION_GUIDES.md) para ejemplos de React, Angular, Vue, Laravel, Android, iOS y Flutter.

### Ejemplo de Respuesta JSON (`/api/v1/liveness/analyze`)

Los valores de ejemplo son ilustrativos; `metrics` y `evidence` pueden variar según la solicitud.

```json
{
  "sessionId": "session_a1b2c3d4e5",
  "status": "completed",
  "liveness": {
    "result": "UNCERTAIN",
    "attackType": "UNKNOWN",
    "score": 0.6234,
    "metrics": {
      "textureScore": 0.71,
      "motionScore": 0.54,
      "screenGlareScore": 0.12,
      "borderScore": 0.0,
      "faceDetected": true,
      "faceInOval": true,
      "challengePassed": false,
      "challengesCompleted": ["BLINK"]
    },
    "reasons": ["Puntuación general insuficiente para confirmar presencia de vida real."]
  },
  "evidence": {
    "referenceImageBase64": "data:image/jpeg;base64,/9j/4AAQSkZJRg...(truncated)",
    "timestamp": "2026-12-11T12:00:00+00:00"
  }
}
```

---

## ⚠️ Alcance y Limitaciones

> **IMPORTANTE:**
> 1. **No es Reconocimiento Facial:** Aletheia Face realiza **únicamente** verificación de presencia humana real (Presentation Attack Detection - PAD). No compara rostros contra documentos de identidad ni realiza reconocimiento biométrico de personas.
> 2. **Motor de Referencia Heurístico:** El motor de referencia en `server/processing/engine.py` utiliza clasificadores en cascada de Haar y análisis espectral de texturas/movimiento con OpenCV. Sirve como base ligera e independiente de modelos propietarios.
> 3. **Calibración y Entornos:** Ningún sistema PAD por visión estándar garantiza una detección 100% infalible sin calibrar las condiciones de iluminación, la resolución de cámara del dispositivo y el entrenamiento de modelos supervisados según el caso de uso específico.

---

## 📄 Licencia
Este proyecto se distribuye bajo la licencia **MIT**. Para más detalles, consulta el archivo [`LICENSE`](LICENSE).
