# Arquitectura

## Componentes y estado

El repositorio contiene contratos TypeScript, una demo/cliente web de referencia y un servicio de referencia FastAPI. El servicio Python procesa imágenes con OpenCV y NumPy. Los directorios de SDKs móviles y adaptadores (`runtimes/onnx`, `runtimes/coreml`, `runtimes/litert`, entre otros) contienen actualmente marcadores, no integraciones listas para producción. Las guías multiplataforma describen cómo consumir la API; no implican que esos SDKs nativos ya existan.

```text
Cámara en la aplicación
        │ fotogramas JPEG/Base64 + retos
        ▼
POST /api/v1/liveness/analyze
        │
        ▼
FastAPI → OpenCV (detección + métricas) → decisión y JSON
        │
        ▼
Aplicación integradora: aplica su propia política de aceptación
```

## Local frente a híbrido

El tipo compartido `ExecutionMode` define `local` y `hybrid`:

- **Local:** la captura y la inferencia ocurren en el dispositivo. Reduce el envío de imágenes y puede funcionar sin red, pero requiere integrar un detector, runtimes/modelos, optimizaciones y gestión de versiones en cada plataforma.
- **Híbrido:** la aplicación captura imágenes localmente y envía la secuencia al servidor para procesarla. Facilita actualizar el motor centralmente, a cambio de latencia, conectividad y tratamiento de datos biométricos.

En el estado actual, `mode` es un campo del contrato TypeScript, pero `AletheiaClient` JavaScript no lo consulta y siempre envía fotogramas a `endpointUrl`. El servidor tampoco implementa un endpoint de ejecución local. Por tanto, usa la API como modo híbrido efectivo; considera `local` una opción arquitectónica para un runtime futuro o propio.

La guía de óvalo y los retos son opciones de flujo (`modeProfile`, `showOvalGuide`, `activeChallenges`), no modos de cómputo. El resultado `liveness.result` se calcula de forma independiente de `challengePassed` y `faceInOval`; el integrador debe exigir esas métricas explícitamente cuando su política lo requiera.

## Flujo de visión por computadora del motor actual

Por cada Data URL/Base64 recibido:

1. Decodifica el contenido con `cv2.imdecode` y convierte cada fotograma a escala de grises.
2. Detecta el rostro de mayor área con `haarcascade_frontalface_default.xml` de OpenCV. Si no encuentra rostro en ningún fotograma, devuelve `UNCERTAIN`, `UNKNOWN`, puntuación `0` y métricas de detección vacías.
3. Calcula señales por región facial:
   - **Textura/nitidez:** varianza del Laplaciano, escalada por `150`; añade una penalización de `0.25` cuando la media de magnitud espectral de la FFT alcanza `180`.
   - **Movimiento:** redimensiona fotogramas grises a `160×120`, calcula diferencias absolutas entre pares consecutivos y normaliza la media.
   - **Reflejos:** convierte a HSV y estima píxeles brillantes con baja saturación (`V > 210`, `S < 50`). También evalúa la varianza de crominancia Cr/Cb en YCrCb; poca variación eleva el indicador.
   - **Bordes:** aplica Canny (`50`, `150`), busca contornos convexos de cuatro vértices que envuelvan el rostro y calcula una puntuación según el área y la relación de aspecto.
4. Calcula `faceInOval` a partir del centro y tamaño del bounding box: centro cercano al centro del fotograma y dimensiones dentro de rangos heurísticos. No estima una elipse facial anatómica.
5. Si se solicitan retos:
   - `TURN_LEFT`/`TURN_RIGHT`: evalúa el desplazamiento horizontal normalizado del centro del rostro entre fotogramas.
   - `ZOOM_IN`: evalúa el aumento relativo del ancho facial.
   - `BLINK`: compara la detección de ojos en la región superior del rostro usando `haarcascade_eye.xml`.
6. Combina textura y movimiento al 50/50 y resta penalizaciones por reflejo y bordes. Aplica umbrales fijos para `LIVE`, `SPOOF` y `UNCERTAIN`, y deriva `attackType` de las señales dominantes.

Estas son heurísticas de referencia; dependen de luz, cámara, encuadre y calidad de imagen. No son un sistema PAD certificado, no deben tratarse como probabilidad y no garantizan resistencia a ataques.

## Integrar un detector ONNX propio (por ejemplo, YuNet)

El directorio `runtimes/onnx` es un marcador; no incluye hoy un adaptador ni pesos ONNX. Una extensión mantenible consiste en aislar la detección tras una interfaz (`detect(frame) -> bounding boxes`) y dejar que los analizadores actuales consuman cajas normalizadas. Así, OpenCV Haar puede seguir como opción por defecto y el runtime ONNX ser opcional.

### Activar el adaptador ONNX del servidor

El servidor incluye un adaptador opcional en `server/processing/onnx_detector.py`. Para activarlo, coloca un modelo `.onnx` compatible con YOLO-face o YuNet en `server/models/`; si hay varios, establece `ALETHEIA_ONNX_MODEL` con la ruta del modelo preferido. Las rutas relativas se resuelven desde `server/`. Reinicia el servidor para cargar el modelo. Sin un modelo encontrado, el adaptador devuelve `None` y el motor conserva el detector Haar de OpenCV (`detectorBackend: "opencv"`); cuando carga uno, informa `"onnx"`.

El adaptador admite salidas YOLO habituales, salidas faciales YuNet con cabezas `cls/obj/bbox` identificadas por stride y filas faciales decodificadas de 15 valores. Define opcionalmente `ALETHEIA_ONNX_CLASSES` como nombres separados por comas en el orden de clases del modelo (por ejemplo, `face,cell phone,screen`) para habilitar la clasificación de pantallas/teléfonos. También utiliza los nombres de clase almacenados en metadatos ONNX cuando están disponibles. Los objetos reconocidos se exponen en `metrics.detectedObjects` como elementos con `label`, `confidence` y `box` (`[x, y, ancho, alto]`); el modelo debe incluir esas clases para detectarlos. Un modelo presente pero inválido o con formato de salida no compatible produce un error explícito; el fallback automático cubre la ausencia del archivo, no errores de modelo.

Ejemplo orientativo para OpenCV `FaceDetectorYN` con un archivo YuNet ONNX compatible con tu versión de OpenCV:

```python
detector = cv2.FaceDetectorYN.create(
    model_path,
    "",
    (frame_width, frame_height),
    score_threshold=0.8,
    nms_threshold=0.3,
    top_k=5000,
)

_, detections = detector.detect(frame_bgr)
boxes = [] if detections is None else [
    tuple(int(round(value)) for value in detection[:4])
    for detection in detections
]
```

En una integración real, administra el tamaño de entrada cuando cambie la resolución, comprueba los resultados vacíos, transforma coordenadas si redimensionas el fotograma y valida la detección con imágenes del entorno objetivo. Si el modelo requiere preprocesamiento u outputs específicos, encapsúlalos dentro del adaptador, no dentro de los cálculos de textura/movimiento.

### Licencias y distribución

El código de este proyecto y ONNX Runtime se distribuyen bajo MIT. Usar un modelo ONNX no cambia automáticamente la licencia del código, pero los pesos, código de terceros y demás dependencias conservan sus propias licencias. Antes de descargar, empaquetar o distribuir YuNet u otro modelo:

1. Verifica la licencia de la versión exacta del modelo y sus términos de uso/distribución.
2. Elige pesos y dependencias compatibles con la distribución deseada (por ejemplo, MIT o Apache-2.0) y conserva sus avisos.
3. Documenta el origen, versión y checksum del modelo; si no puedes confirmar que su licencia es compatible, no lo redistribuyas.
4. Mantén los pesos opcionales o descargables por separado cuando su licencia o tamaño lo requiera.

La licencia MIT del repositorio no convierte automáticamente en MIT ningún modelo de terceros.

## Operación segura

Las imágenes faciales son datos sensibles. Usa TLS, autenticación, límites de tamaño/frecuencia, retención mínima, controles de acceso y una política de consentimiento adecuada. El servidor de referencia habilita CORS para cualquier origen y no añade autenticación; configúralo antes de exponerlo. Evita registrar Data URLs. La salida solo informa presencia probable, no identidad, y debe combinarse con controles del producto y validación específica del riesgo.
