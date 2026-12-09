# Álbum de Cumpleaños de Carito — Gemini Memory Studio

Convierte la carpeta [`Imagenes/`](Imagenes) (fotos y videos) en un álbum interactivo de cumpleaños impulsado por la **Gemini API** (`google-genai` + Interactions API).

## Qué incluye esta integración con Gemini API

1. **Curador multimodal de recuerdos (`gemini-4-hydrogen`)**:
   - Analiza cada foto y video de `Imagenes/` mediante `client.interactions.create()` con salida JSON estructurada (`response_format`).
   - Genera títulos emotivos, descripciones, etiquetas de momento (`celebración`, `risas`, `ternura`, `aventura`, `recuerdo`) y un orden sugerido para la historia.
   - Redacta una **Carta de Cumpleaños** personalizada integrando los recuerdos encontrados (`memories.json`).
2. **Dedicatoria narrada con voz (`gemini-3.8-flash-tts`)**:
   - Convierte la carta de cumpleaños en audio expresivo (`assets/dedicatoria_carito.wav`) usando anotaciones `speech_metadata`.
3. **Portada ilustrada (`gemini-nano-banana-2.1`)**:
   - Genera una ilustración conmemorativa de cumpleaños (`assets/portada_carito.png`) para la cabecera del álbum.
4. **Página web interactiva lista para subir a tu repo (`index.html`, `styles.css`, `app.js`, `gallery-data.js`)**:
   - Generado por `build_album.py` (sin dependencias externas): carta interactiva dentro de un sobre con sello de cera, galería filtrable para las fotos y videos de `Imagenes/`, visor lightbox, pastel interactivo para pedir un deseo con confeti y reproductor de audio para la dedicatoria.

## Requisitos

- Python 3.11+ (probado con Python 3.12)
- Una clave de API de [Google AI Studio](https://aistudio.google.com/apikey)

## Instalación rápida

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Configura tu API key en la sesión de PowerShell (o crea un archivo `.env` basado en `.env.example`):

```powershell
$env:GEMINI_API_KEY = "tu_api_key_aqui"
```

## Uso

### 1. Generar el álbum curado con Gemini API

```powershell
python curate_memories.py
```

Opciones útiles:
- `python curate_memories.py --name "Carito"` — personaliza el nombre de la homenajeada.
- `python curate_memories.py --skip-tts` — omite la narración de audio.
- `python curate_memories.py --skip-cover` — omite la generación de portada ilustrada.
- `python curate_memories.py --force` — vuelve a analizar todos los archivos aunque ya estén en caché en `memories.json`.

### 2. Reconstruir `gallery-data.js` desde `Imagenes/` (sin llamadas a la API)

```powershell
python build_album.py
```

Después abre `index.html` en tu navegador o sube la carpeta completa a tu repositorio (compatible con GitHub Pages, Netlify o Vercel).

## Pruebas unitarias

```powershell
python -m unittest discover -s tests -v
```
