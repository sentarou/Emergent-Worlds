# Changelog

## [0.1.2] - 2027-01-01

### Fixed
- Evitado `UnicodeEncodeError` por caracteres surrogate UTF-16 sueltos (`\ud83c`) emitidos por el modelo: `archive.pack()` codifica con `utf-8` (`replace`) y `simulate.infer()` rechaza decisiones con surrogates para reintentarlas automáticamente.

## [0.1.1] - 2027-01-01

### Changed
- Modelo local por defecto cambiado de `lfm3:latest` a `qwen3.5:latest` en `archive.py`, `go.py` y `web/app.js` para decisiones de supervivencia y trabajo más coherentes.

## [0.1.0] - 2027-01-01

### Added
- Soporte nativo para Ollama local (`/api/chat` con streaming NDJSON y salida estructurada JSON) usando `lfm3:latest` como modelo por defecto (`--model`, `--ollama-url`, `--llama`).
- Módulo compartido `i18n.py` para mapear claves canónicas de la simulación a etiquetas en español sin romper determinismo, mapas ni CSS.

### Changed
- Traducción completa al español de todos los prompts del sistema y de residentes, opciones, memorias, eventos, errores y notificaciones en `archive.py`, `simulate.py`, `go.py`, `society.py`, `survival.py`, `frontier.py`, `progress.py`, `naming.py`, `gifts.py` y `keeper.py`.
- Traducción completa al español de la interfaz web del observador (`web/index.html`, `web/app.js`) y del panel privado de regalos (`web/keeper.html`), con nombre de modelo dinámico en lugar de referencia fija a Qwen3.
- Actualización de `verify.py`, `public/build.py` y la suite de pruebas (`82` pruebas pasando con `py -m unittest discover`).
