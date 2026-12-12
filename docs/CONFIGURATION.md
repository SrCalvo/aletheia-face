# Configuración

Esta guía describe el contrato TypeScript de `packages/contracts/src/types.ts`, el SDK JavaScript de referencia y el servidor FastAPI. No todas las opciones del contrato tienen efecto en todos los runtimes; la columna **Estado actual** distingue las opciones implementadas de las previstas para integraciones propias.

## Opciones

| Opción | Tipo | Valor predeterminado | Estado actual |
| --- | --- | --- | --- |
| `mode` | `'local' \| 'hybrid'` | No definido en el contrato | Campo requerido por `AletheiaConfig`. Describe la arquitectura elegida: inferencia local o combinación de cliente y servidor. El SDK JavaScript de referencia envía los fotogramas al servidor en ambos casos; no implementa inferencia local ni lee esta opción. |
| `modeProfile` | `'passive' \| 'oval' \| 'active_challenges'` | `'passive'` en el SDK JavaScript | `passive` desactiva los retos en el SDK; `oval` presenta la guía; `active_challenges` permite los retos configurados. |
| `showOvalGuide` | `boolean` | `false`, salvo que `modeProfile` sea `oval` o `active_challenges` | Muestra u oculta el óvalo SVG en el SDK web. El servidor calcula `metrics.faceInOval` para evaluar centrado y tamaño. |
| `activeChallenges` | `ChallengeType[]` | `[]` | El SDK envía la lista al endpoint. El motor actual evalúa `BLINK`, `TURN_LEFT`, `TURN_RIGHT` y `ZOOM_IN`. `SMILE` y `NONE` existen en el tipo TypeScript, pero no son retos activos implementados por el motor. |
| `captureEvidence` | `boolean` | `true` | El servidor incluye `evidence` si además recibió al menos un fotograma. La evidencia actual es una cadena truncada del primer fotograma, no el archivo completo. |
| `minConfidenceScore` | `number` | Sin valor | Definido en el contrato, pero aún no aplicado por el SDK JavaScript ni por el motor FastAPI. El umbral de decisión del motor es fijo. |
| `endpointUrl` | `string` | `'/api/v1/liveness/analyze'` | Opción específica del SDK JavaScript para cambiar la URL del endpoint. |
| `frameCount` | `number` | `6` | Opción específica del SDK JavaScript: fotogramas capturados por cada reto, o en modo pasivo. |
| `intervalMs` | `number` | `250` | Opción específica del SDK JavaScript: espera entre capturas, en milisegundos. |

El contrato `AletheiaConfig` requiere `mode`; los ejemplos de SDK JavaScript pueden omitirlo porque el cliente actual no lo consulta. Para una integración tipada, inclúyelo y considera `mode` una indicación arquitectónica hasta que el runtime de destino lo implemente.

### Retos disponibles

| Valor | Evaluación en el motor actual |
| --- | --- |
| `BLINK` | Cambio entre al menos dos ojos detectados y menos de dos en fotogramas consecutivos, mediante una cascada Haar de OpenCV. |
| `TURN_LEFT` | Desplazamiento horizontal del centro del bounding box respecto al primer rostro detectado. |
| `TURN_RIGHT` | Desplazamiento horizontal en la dirección opuesta. |
| `ZOOM_IN` | Aumento relativo del ancho del rostro respecto al primer fotograma con rostro. |
| `SMILE`, `NONE` | No evaluados como retos activos por el motor actual. |

Los umbrales son heurísticos y no constituyen una prueba de identidad. Si el cliente solicita un reto no soportado, `challengePassed` será `false`. Si no solicita ninguno, será `true`; verifica por separado `faceDetected`.

## Perfiles de ejemplo

Los siguientes objetos se pueden pasar a `AletheiaClient` en el navegador. `mode` documenta la arquitectura deseada, pero el SDK web de referencia siempre usa el endpoint.

### Modo Pasivo

```js
const config = {
  mode: 'hybrid',
  modeProfile: 'passive',
  showOvalGuide: false,
  activeChallenges: [],
  captureEvidence: false
};
```

### Modo Óvalo Clásico

```js
const config = {
  mode: 'hybrid',
  modeProfile: 'oval',
  showOvalGuide: true,
  activeChallenges: [],
  captureEvidence: true
};
```

### Modo Alta Seguridad (Óvalo + Retos)

```js
const config = {
  mode: 'hybrid',
  modeProfile: 'active_challenges',
  showOvalGuide: true,
  activeChallenges: ['BLINK', 'TURN_LEFT', 'TURN_RIGHT', 'ZOOM_IN'],
  captureEvidence: true,
  minConfidenceScore: 0.8 // Reservado: no se aplica en el motor actual.
};
```

Para activar retos desde la demo, desmarca **Modo pasivo únicamente** y selecciona los retos deseados. El motor informa el resultado en `metrics.challengePassed`; la decisión `liveness.result` no incorpora automáticamente ese resultado. La aplicación integradora debe decidir explícitamente si exige que los retos pasen.

## Ejemplo TypeScript

```ts
import type { AletheiaConfig, ChallengeType } from '../packages/contracts/src/types';

const activeChallenges: ChallengeType[] = ['BLINK', 'ZOOM_IN'];
const config: AletheiaConfig = {
  mode: 'hybrid',
  modeProfile: 'active_challenges',
  showOvalGuide: true,
  activeChallenges,
  captureEvidence: true,
  minConfidenceScore: 0.8
};
```
