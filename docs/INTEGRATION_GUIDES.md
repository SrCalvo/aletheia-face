# Guías de integración

Todas las plataformas consumen el mismo endpoint JSON: `POST /api/v1/liveness/analyze`. Envía fotogramas JPEG como Data URLs Base64 y comprueba tanto `liveness.result` como las métricas que requiera tu política. Consulta la [referencia de API](./API_REFERENCE.md) para el esquema completo.

## Vanilla JavaScript / Web

Sirve la página desde HTTPS o `localhost` (la cámara no funciona desde un contexto inseguro). El servidor de referencia monta el SDK en `/sdk/aletheia.js` y la demo en `/`.

```html
<video id="camera" autoplay muted playsinline></video>
<button id="start">Activar cámara</button>
<button id="check">Verificar</button>
<pre id="result"></pre>

<script type="module">
  import { AletheiaClient } from '/sdk/aletheia.js';

  const video = document.querySelector('#camera');
  const output = document.querySelector('#result');
  const client = new AletheiaClient({
    endpointUrl: 'http://localhost:8000/api/v1/liveness/analyze',
    frameCount: 6,
    intervalMs: 250,
    captureEvidence: false,
    showOvalGuide: true,
    modeProfile: 'active_challenges',
    activeChallenges: ['BLINK', 'TURN_LEFT']
  });

  document.querySelector('#start').addEventListener('click', async () => {
    await client.startCamera(video);
  });

  document.querySelector('#check').addEventListener('click', async () => {
    try {
      const response = await client.captureAndAnalyze(video);
      output.textContent = JSON.stringify(response, null, 2);
    } catch (error) {
      output.textContent = `Error: ${error.message}`;
    }
  });

  window.addEventListener('pagehide', () => client.stopCamera());
</script>
```

En un despliegue del mismo origen, usa una URL relativa (`/api/v1/liveness/analyze`). Con un origen distinto, configura CORS en el servidor; el CORS abierto actual es solo una configuración de referencia.

## React

El SDK web se puede usar desde un componente React. Mantén una instancia estable y detén la cámara al desmontar.

```jsx
import { useEffect, useRef, useState } from 'react';
import { AletheiaClient } from '/sdk/aletheia.js';

export function LivenessCheck() {
  const videoRef = useRef(null);
  const clientRef = useRef(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    clientRef.current = new AletheiaClient({
      endpointUrl: '/api/v1/liveness/analyze',
      showOvalGuide: true,
      modeProfile: 'active_challenges',
      activeChallenges: ['BLINK', 'ZOOM_IN'],
      captureEvidence: false
    });
    return () => clientRef.current?.stopCamera();
  }, []);

  async function start() {
    await clientRef.current.startCamera(videoRef.current);
  }

  async function analyze() {
    try {
      setResult(await clientRef.current.captureAndAnalyze(videoRef.current));
    } catch (error) {
      setResult({ error: error.message });
    }
  }

  return (
    <section>
      <video ref={videoRef} autoPlay muted playsInline />
      <button onClick={start}>Activar cámara</button>
      <button onClick={analyze}>Verificar</button>
      <pre>{result ? JSON.stringify(result, null, 2) : 'Sin resultado'}</pre>
    </section>
  );
}
```

## Angular

Usa `HttpClient` para el POST y conecta tu componente/capturador de cámara para proporcionar los Data URLs.

```ts
// liveness.service.ts
import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface LivenessResponse {
  sessionId: string;
  status: 'completed' | 'failed' | 'timeout';
  liveness: {
    result: 'LIVE' | 'SPOOF' | 'UNCERTAIN';
    attackType: 'NONE' | 'PRINTED_PHOTO' | 'SCREEN_REPLAY' | 'STATIC_ATTACK' | 'UNKNOWN';
    score: number;
    metrics: Record<string, number | boolean | string[]>;
    reasons: string[];
  };
}

@Injectable({ providedIn: 'root' })
export class LivenessService {
  private readonly endpoint = '/api/v1/liveness/analyze';

  constructor(private readonly http: HttpClient) {}

  analyze(frames: string[], challenges: string[] = []): Observable<LivenessResponse> {
    return this.http.post<LivenessResponse>(this.endpoint, {
      frames,
      challenges,
      captureEvidence: false
    });
  }
}
```

Registra `provideHttpClient()` en la configuración de la aplicación (o importa `HttpClientModule` en aplicaciones basadas en módulos) y llama `service.analyze(frames, ['BLINK'])` cuando termine la captura.

Para obtener `frames` desde un elemento `<video>`, puedes usar este helper en el componente:

```ts
export async function captureFrames(
  video: HTMLVideoElement,
  count = 6,
  intervalMs = 250
): Promise<string[]> {
  const canvas = document.createElement('canvas');
  canvas.width = video.videoWidth || 640;
  canvas.height = video.videoHeight || 480;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('No se pudo crear el contexto Canvas.');

  const frames: string[] = [];
  for (let index = 0; index < count; index += 1) {
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    frames.push(canvas.toDataURL('image/jpeg', 0.8));
    await new Promise(resolve => setTimeout(resolve, intervalMs));
  }
  return frames;
}
```

## Vue

Instala el SDK JavaScript en tu build o ajusta la ruta de importación al servirlo desde FastAPI.

```vue
<script setup>
import { onBeforeUnmount, ref } from 'vue';
import { AletheiaClient } from '/sdk/aletheia.js';

const video = ref(null);
const result = ref(null);
const client = new AletheiaClient({
  endpointUrl: '/api/v1/liveness/analyze',
  showOvalGuide: true,
  modeProfile: 'active_challenges',
  activeChallenges: ['TURN_LEFT', 'TURN_RIGHT'],
  captureEvidence: false
});

async function startCamera() {
  await client.startCamera(video.value);
}

async function analyze() {
  try {
    result.value = await client.captureAndAnalyze(video.value);
  } catch (error) {
    result.value = { error: error.message };
  }
}

onBeforeUnmount(() => client.stopCamera());
</script>

<template>
  <video ref="video" autoplay muted playsinline />
  <button @click="startCamera">Activar cámara</button>
  <button @click="analyze">Verificar</button>
  <pre>{{ result }}</pre>
</template>
```

## Laravel / PHP

En un flujo backend, la aplicación cliente sube los fotogramas a Laravel y Laravel llama al servicio Aletheia. Guarda la URL base en configuración/variables de entorno y usa HTTPS entre servicios.

```php
use Illuminate\Support\Facades\Http;

$baseUrl = rtrim(config('services.aletheia.url'), '/');

$response = Http::acceptJson()
    ->timeout(20)
    ->post($baseUrl . '/api/v1/liveness/analyze', [
        'frames' => $frames, // array de Data URLs Base64
        'captureEvidence' => false,
        'challenges' => ['BLINK', 'TURN_LEFT'],
    ])
    ->throw();

$liveness = $response->json('liveness');
$passed = $liveness['result'] === 'LIVE'
    && ($liveness['metrics']['challengePassed'] ?? false)
    && ($liveness['metrics']['faceInOval'] ?? false);
```

En `config/services.php`, añade `'aletheia' => ['url' => env('ALETHEIA_URL', 'http://localhost:8000')]` y define `ALETHEIA_URL=https://aletheia.internal` en el entorno. Valida límites de carga y nunca registres imágenes Base64 en logs.

## Android (Kotlin), iOS (Swift) y Flutter

Estas plataformas no tienen todavía un SDK funcional en sus directorios `sdk/`; los siguientes ejemplos consumen directamente la API HTTP. Captura JPEG localmente con CameraX/Camera2 en Android, AVFoundation en iOS, o `camera` en Flutter. Convierte cada JPEG a `data:image/jpeg;base64,<contenido>` antes de añadirlo a `frames`.

### Android / Kotlin

Este ejemplo usa `HttpURLConnection` y `org.json`, disponibles en Android. Ejecútalo en un dispatcher/hilo de I/O, nunca en el hilo principal.

```kotlin
import java.net.HttpURLConnection
import java.net.URL
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject

fun jpegDataUrl(jpeg: ByteArray): String =
    "data:image/jpeg;base64," + Base64.encodeToString(jpeg, Base64.NO_WRAP)

fun analyzeLiveness(endpoint: String, frames: List<String>): JSONObject {
    val body = JSONObject()
        .put("frames", JSONArray(frames))
        .put("captureEvidence", false)
        .put("challenges", JSONArray(listOf("BLINK", "ZOOM_IN")))

    val connection = URL(endpoint).openConnection() as HttpURLConnection
    connection.requestMethod = "POST"
    connection.connectTimeout = 5_000
    connection.readTimeout = 20_000
    connection.doOutput = true
    connection.setRequestProperty("Content-Type", "application/json")
    connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }

    val status = connection.responseCode
    val stream = if (status in 200..299) connection.inputStream else connection.errorStream
    val responseText = stream?.bufferedReader()?.use { it.readText() } ?: ""
    connection.disconnect()
    if (status !in 200..299) error("Aletheia respondió HTTP $status: $responseText")
    return JSONObject(responseText)
}
```

Con el emulador Android estándar, el host de desarrollo suele ser `10.0.2.2`, no `localhost`. En dispositivos físicos usa una dirección accesible en la red o un túnel HTTPS. Declara `android.permission.INTERNET` y evita habilitar tráfico HTTP en texto claro para producción.

### iOS / Swift

```swift
import Foundation

struct LivenessRequest: Encodable {
    let frames: [String]
    let captureEvidence: Bool
    let challenges: [String]
}

func jpegDataURL(_ jpeg: Data) -> String {
    "data:image/jpeg;base64,\(jpeg.base64EncodedString())"
}

func analyzeLiveness(endpoint: URL, frames: [String]) async throws -> Data {
    var request = URLRequest(url: endpoint)
    request.httpMethod = "POST"
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    request.httpBody = try JSONEncoder().encode(
        LivenessRequest(
            frames: frames,
            captureEvidence: false,
            challenges: ["BLINK", "ZOOM_IN"]
        )
    )

    let (data, response) = try await URLSession.shared.data(for: request)
    guard let http = response as? HTTPURLResponse else {
        throw URLError(.badServerResponse)
    }
    guard (200..<300).contains(http.statusCode) else {
        throw NSError(
            domain: "Aletheia",
            code: http.statusCode,
            userInfo: [NSLocalizedDescriptionKey: String(data: data, encoding: .utf8) ?? ""]
        )
    }
    return data
}
```

Usa `URLSession` desde una tarea asíncrona y solicita permiso de cámara con un mensaje de uso claro en `Info.plist`. Los simuladores/dispositivos necesitan una URL que puedan alcanzar; no asumas que `localhost` apunta al servidor de desarrollo.

### Flutter / Dart

Añade `http` a `dependencies` y utiliza una URL HTTPS alcanzable desde el dispositivo.

```dart
import 'dart:convert';
import 'dart:typed_data';
import 'package:http/http.dart' as http;

String jpegDataUrl(Uint8List jpeg) =>
    'data:image/jpeg;base64,${base64Encode(jpeg)}';

Future<Map<String, dynamic>> analyzeLiveness(
  Uri endpoint,
  List<String> frames,
) async {
  final response = await http.post(
    endpoint,
    headers: {'Content-Type': 'application/json'},
    body: jsonEncode({
      'frames': frames,
      'captureEvidence': false,
      'challenges': ['BLINK', 'ZOOM_IN'],
    }),
  );

  if (response.statusCode < 200 || response.statusCode >= 300) {
    throw Exception('Aletheia HTTP ${response.statusCode}: ${response.body}');
  }
  return jsonDecode(response.body) as Map<String, dynamic>;
}
```

## Arquitectura recomendada por capacidad del dispositivo

La captura, el permiso de cámara y la interfaz permanecen en la aplicación. El endpoint de referencia procesa las imágenes en el servidor. El modo `local` requiere que la aplicación incorpore un runtime/modelo en el propio dispositivo; esos SDK y adaptadores aún no están implementados en este repositorio.

| Gama | Recomendación | Consideraciones |
| --- | --- | --- |
| Baja | Híbrida: captura JPEG reducida y muestreada (por ejemplo, 320×240, 4–6 fotogramas) y análisis en un servidor cercano. | Minimiza cómputo y uso de batería. Ajusta latencia, datos y calidad; no reduzcas hasta perder el rostro. |
| Media | Híbrida: guía/encuadre local y análisis de una secuencia moderada (por ejemplo, 640×480, 6–12 fotogramas). | Mantén controlados el tamaño de carga y los tiempos de espera. Si añades detector local, úsalo para UX y conserva el servidor como verificación opcional. |
| Alta | Local o híbrida: detector ONNX cuantizado en el dispositivo para una respuesta rápida, con evaluación local o envío selectivo de evidencia al servidor. | Diseña la política de privacidad, la gestión de modelos y la equivalencia de resultados entre runtimes. No asumas que local es más preciso sin validarlo. |

Los tamaños y cantidades son puntos de partida, no valores garantizados. Prueba en los dispositivos objetivo, limita la carga total y aplica la misma política de aceptación en todos los clientes. Aletheia Face no compara la identidad de una persona ni sustituye autenticación.
