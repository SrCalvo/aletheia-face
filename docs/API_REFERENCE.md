# Referencia de la API

El servidor de referencia usa FastAPI y escucha en el puerto `8000` cuando se inicia según el [README](../README.md). Los ejemplos usan `http://localhost:8000`; en producción, reemplázalo por un host accesible mediante HTTPS.

## `GET /api/health`

Comprueba que el servidor responde.

**Respuesta `200 OK`:**

```json
{
  "status": "ok",
  "engine": "Aletheia-OpenCV-v0.1.0"
}
```

## `POST /api/v1/liveness/analyze`

Analiza una secuencia de imágenes JPEG, PNG u otros formatos que OpenCV pueda decodificar. El contenido puede ser Base64 puro o un Data URL como `data:image/jpeg;base64,...`.

**Cabecera:** `Content-Type: application/json`

### Solicitud

| Campo | Tipo | Requerido | Predeterminado | Descripción |
| --- | --- | --- | --- | --- |
| `frames` | `string[]` | Sí | — | Fotogramas codificados como Base64. Puede ser una lista vacía; en ese caso el endpoint devuelve `UNCERTAIN`. |
| `captureEvidence` | `boolean` | No | `true` | Solicita incluir el objeto `evidence`. Solo se incluye si `frames` no está vacío. |
| `challenges` | `string[]` | No | `[]` | Retos que se evaluarán: `BLINK`, `TURN_LEFT`, `TURN_RIGHT`, `ZOOM_IN`. Valores desconocidos no pasan la validación del reto. |

```json
{
  "frames": [
    "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ...",
    "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ..."
  ],
  "captureEvidence": true,
  "challenges": ["BLINK", "TURN_LEFT"]
}
```

### Respuesta

Con una solicitud válida, el servidor devuelve `200 OK`, incluso si no detecta rostro. La respuesta completa tiene esta forma:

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
    "reasons": [
      "Puntuación general insuficiente para confirmar presencia de vida real."
    ]
  },
  "evidence": {
    "referenceImageBase64": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ...(truncated)",
    "timestamp": "2026-12-11T12:00:00+00:00"
  }
}
```

`evidence` se omite si `captureEvidence` es `false` o si no se enviaron fotogramas. `referenceImageBase64` **no es el fotograma completo**: el servidor conserva solo los primeros 120 caracteres de `frames[0]` y añade `...(truncated)`. El timestamp se genera en UTC con formato ISO 8601.

### Campos de `liveness`

| Campo | Valores / tipo | Significado |
| --- | --- | --- |
| `result` | `LIVE`, `SPOOF`, `UNCERTAIN` | Decisión heurística de presencia. `UNCERTAIN` indica que no se confirma ninguna de las otras dos categorías. |
| `attackType` | `NONE`, `PRINTED_PHOTO`, `SCREEN_REPLAY`, `STATIC_ATTACK`, `UNKNOWN` | Clasificación del patrón observado; no equivale a una identificación de la persona. |
| `score` | Número entre `0` y `1` | Puntuación combinada, redondeada a cuatro decimales. No es una probabilidad calibrada. |
| `reasons` | `string[]` | Explicaciones generadas en español para la decisión. |

`status` actualmente es siempre `completed` para solicitudes válidas. El formato admite `failed` y `timeout` en contratos del cliente, pero el servidor de referencia no los emite.

### Campos de `metrics`

| Campo | Tipo | Significado |
| --- | --- | --- |
| `textureScore` | `number` | Nitidez/textura facial calculada con varianza Laplaciana y una penalización espectral. |
| `motionScore` | `number` | Diferencia media entre fotogramas en escala de grises. |
| `screenGlareScore` | `number` | Indicador heurístico de reflejos y uniformidad cromática. |
| `borderScore` | `number` | Indicador de contornos rectangulares envolventes. |
| `faceDetected` | `boolean` | Se detectó al menos un rostro en la secuencia. |
| `faceInOval` | `boolean` | Algún rostro detectado estuvo dentro de los rangos de posición y tamaño configurados para la guía. |
| `challengePassed` | `boolean` | `true` cuando todos los retos solicitados fueron completados. Con una lista vacía también es `true`, incluso si no se detectó rostro; valida `faceDetected` además. |
| `challengesCompleted` | `string[]` | Retos solicitados que el motor consideró completados. |

Si no se detecta rostro, las puntuaciones son `0`, `faceDetected` y `faceInOval` son `false`, `challengesCompleted` es `[]`, y la decisión es `UNCERTAIN` con `attackType: UNKNOWN`.

**Importante:** `challengePassed` y `faceInOval` son métricas separadas; no alteran automáticamente `result`. Si tu política requiere superar todos los retos o encajar en el óvalo, compruébalo en la aplicación antes de aceptar la sesión.

## Decisión y `attackType`

El motor combina `0.5 × textureScore + 0.5 × motionScore` y resta penalizaciones por reflejos o bordes. Los umbrales actuales son fijos:

- `LIVE`: puntuación final ≥ `0.78`, movimiento ≥ `0.35`, reflejo ≤ `0.35` y bordes ≤ `0.40`.
- `SPOOF`: puntuación final < `0.45`, movimiento < `0.15`, reflejo > `0.35`, bordes > `0.40` o textura < `0.35`.
- En los demás casos: `UNCERTAIN`.

`attackType` se asigna a `NONE` para `LIVE`; a `SCREEN_REPLAY` si destacan reflejos/bordes; a `PRINTED_PHOTO` si la textura es baja; a `STATIC_ATTACK` si el movimiento es muy bajo; y a `UNKNOWN` en los demás casos.

## Códigos HTTP y errores

| Código | Cuándo ocurre |
| --- | --- |
| `200` | Solicitud válida, incluso con `frames: []` o sin rostro detectable. |
| `404` | Ruta inexistente. |
| `405` | Método HTTP no admitido para la ruta. |
| `422` | JSON inválido o campos incompatibles con el esquema Pydantic; FastAPI devuelve `detail` con información de validación. |
| `500` | Excepción no controlada del servidor. La respuesta depende de FastAPI/ASGI y no tiene un formato de error propio estable. |

La aplicación no implementa respuestas `401`/`403`, límites de tamaño de petición ni un esquema de errores propio. Un proxy o plataforma de despliegue puede rechazar peticiones antes de que lleguen a FastAPI (por ejemplo, por tamaño o cuota). No expongas el servidor de referencia sin configurar autenticación, límites, TLS y CORS apropiados.

## Probar con `curl`

```sh
curl http://localhost:8000/api/health

curl -X POST http://localhost:8000/api/v1/liveness/analyze \
  -H "Content-Type: application/json" \
  -d '{"frames":[],"captureEvidence":false,"challenges":[]}'
```
