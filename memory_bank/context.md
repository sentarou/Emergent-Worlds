# Emergent-Worlds — Contexto del Proyecto

## Stack y Arquitectura
- **Backend:** Python 3.13 (biblioteca estándar: `sqlite3`, `http.server`, `urllib.request`, `concurrent.futures`).
  - `go.py`: lanzador principal; por defecto usa Ollama local (`--model lfm3:latest`, `--ollama-url http://127.0.0.1:11434`, `--llama` para modo legado llama.cpp).
  - `simulate.py`: bucle de turnos en español, `prepare()` con schema JSON estructurado para `/api/chat` (`stream: true`, `think: false`), `infer()` compatible con NDJSON de Ollama y SSE.
  - `i18n.py`: diccionario único de etiquetas en español para claves canónicas (lugares, estaciones, fases, clima, políticas, proyectos, roles, biomas, recursos, condiciones, causas, herramientas).
  - `archive.py`: SQLite WAL (`~/.emergent-worlds/alder.sqlite3`), `MODEL = os.environ.get('EW_MODEL', 'lfm3:latest')`.
  - `society.py`, `survival.py`, `frontier.py`, `progress.py`, `naming.py`, `gifts.py`, `keeper.py`: reglas deterministas y generación de prompts/eventos/memorias en español.
  - `observer.py`: observador HTTP read-only en `:17881`.
- **Frontend:** Vanilla HTML/CSS/JS en español (`web/index.html`, `web/app.js`, `web/keeper.html`).
- **Tests:** `py -m unittest discover` (82 pruebas pasando).

## Estado Actual
- Localización completa al español (prompts, simulación y UI web) completada y verificada.
- Motor local migrado a Ollama con `lfm3:latest` y verificado con `--self-test` y `--test-model`.
- Servidor activo en `http://127.0.0.1:17881/` ejecutando la simulación en vivo con `lfm3:latest`.

## Reglas de Negocio Claves
- **Claves canónicas intactas:** Acciones (`harvest`, `rest`, `talk`, `tend`, etc.), lugares (`Orchards`, `Woodlands`, etc.), biomas, estaciones, fases, clima, condiciones (`Healthy`, `Critical`, etc.), recursos y estados permanecen en inglés internamente para compatibilidad con `map.js`, `atlas.js`, `style.css` y `naming.py`.
- **Capa de presentación en español:** Prompts, eventos, memorias y UI usan `i18n.py` y mapas en `web/app.js` / `web/keeper.html`.
- **Cero comentarios en código:** Sin comentarios `#`, `//`, `/* */` o `<!-- -->` en archivos editados.
- **Sin `git commit` directo:** Usar `git-push-mcp` sobre rama `agent-dev`.

## Credenciales / Entorno
- Windows 11 / PowerShell, Python 3.13 (`py`), Ollama local en `http://127.0.0.1:11434` con `lfm3:latest`.
- Observador web: `http://127.0.0.1:17881/`.

## Contexto Extendido (`Agent-Brain`)
- `wiki/proyectos/emergent-worlds/index.md`
- `wiki/index.md`
