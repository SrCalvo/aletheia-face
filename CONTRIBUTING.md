# Guía de Contribución a Aletheia Face

¡Gracias por tu interés en contribuir a **Aletheia Face**! Como proyecto open source, agradecemos tus aportes, correcciones de errores, mejoras en la documentación y sugerencias.

---

## 🌿 Flujo de Trabajo de Ramas (Git Workflow)

Seguimos una estrategia basada en Git Flow simplificado:

- **`main`**: Contiene exclusivamente código estable y listo para producción. Cada entrega a `main` debe corresponder a una versión etiquetada (*release*).
- **`develop`**: Rama principal de integración para el desarrollo activo. Todas las caracteristicas y correcciones se integran aquí primero.
- **`feat/<nombre-funcionalidad>`**: Ramas temporales creadas a partir de `develop` para desarrollar nuevas características.
- **`fix/<nombre-error>`**: Ramas temporales para la corrección de errores específicos.

### Pasos para enviar un Pull Request (PR):
1. Haz un *fork* del repositorio o crea una nueva rama a partir de `develop`:
   ```bash
   git checkout develop
   git pull origin develop
   git checkout -b feat/mi-nueva-funcionalidad
   ```
2. Realiza tus cambios asegurándote de seguir las guías de código del proyecto.
3. Asegúrate de que todas las pruebas pasen en verde.
4. Abre un Pull Request dirigido hacia la rama **`develop`**.

---

## 📝 Estilo de Commits (Conventional Commits)

Solicitamos que todos los mensajes de commit sigan la especificación de [Conventional Commits](https://www.conventionalcommits.org/):

Formato: `<tipo>(<alcance>): <descripción corta>`

**Tipos permitidos:**
- **`feat`**: Nueva funcionalidad para el usuario o SDK.
- **`fix`**: Corrección de un error o falla.
- **`docs`**: Cambios en la documentación.
- **`test`**: Adición o modificación de pruebas.
- **`chore`**: Tareas de mantenimiento, configuración de dependencias o builds.
- **`refactor`**: Reorganización de código sin cambiar la funcionalidad existente.

**Ejemplos:**
- `feat(sdk-js): add support for active blink challenge`
- `fix(server): resolve image decoding issue for webp formats`
- `docs(readme): update android installation steps`
- `test(api): add unit tests for health check endpoint`

---

## 🧪 Cómo Ejecutar las Pruebas

Antes de enviar tu Pull Request, debes verificar que las pruebas pasen correctamente en tu entorno local.

### Pruebas Backend (Python / pytest):

**En Windows:**
```powershell
server\.venv\Scripts\pytest tests/ -v
```

**En Linux / macOS:**
```bash
server/.venv/bin/pytest tests/ -v
```

---

## ⚖️ Código de Conducta
Mantenemos un ambiente respetuoso, inclusivo y colaborativo. Sé cordial en las discusiones y revisiones de código.
