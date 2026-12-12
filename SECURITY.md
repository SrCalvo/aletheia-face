# Política de Seguridad

En el proyecto **Aletheia Face**, la privacidad y la seguridad de la información son prioridades fundamentales. 

---

## 🔒 Privacidad y Procesamiento Biométrico

- **No Almacenamiento Biométrico por Defecto:** Aletheia Face es una biblioteca open source de detección de presencia de vida (**Anti-Spoofing / PAD**). No almacena vectores biométricos, plantillas de rostros ni bases de datos de identificación por defecto.
- **Transmisión Efímera:** El procesamiento de imágenes y fotogramas en el servidor de referencia se realiza de forma efímera en memoria para generar el análisis de textura y movimiento.
- **Responsabilidad del Integrador:** Es responsabilidad estricta del desarrollador o la organización que integra Aletheia Face garantizar el cumplimiento de las normativas de protección de datos personales y biometría aplicables en su jurisdicción (como el RGPD, CCPA, etc.).

---

## 🐛 Reporte Responsable de Vulnerabilidades

Si descubres una vulnerabilidad de seguridad en Aletheia Face, te solicitamos amablemente que **no abras un issue público** en GitHub.

En su lugar, sigue estos pasos para reportarla de forma responsable:

1. Envía un correo electrónico detallado a **`j.jazael11@hotmail.com`** o contacta directamente al mantenedor a través de los canales privados del proyecto.
2. Incluye en tu reporte:
   - Descripción clara del problema de seguridad.
   - Pasos detallados para reproducir el fallo o un concepto de prueba (*Proof of Concept*).
   - Componente o SDK afectado (`server`, `sdk/javascript`, `runtimes`, etc.).
   - Impacto potencial estimado.

Nos comprometemos a:
- Acusar recibo de tu reporte dentro de las primeras 48 horas.
- Evaluar el impacto y mantenerte informado sobre el progreso de la solución.
- Publicar un parche de seguridad y darte el debido crédito (si así lo deseas) una vez que la vulnerabilidad haya sido mitigada.

¡Gracias por ayudar a mantener Aletheia Face seguro para toda la comunidad!
