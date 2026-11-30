# TODO

## Estado de los tests

- [ ] Ejecutar `python3 -m pytest`: **no se ha podido ejecutar** en la rutina de inicio del 2026-11-29 (se denegó el permiso para lanzar el comando). Tests que hay, 16 en total:
  - `tests/test_data.py` (5): `test_validate_ok`, `test_validate_falta_columna`, `test_validate_winner_raro`, `test_load_raw_archivo_no_existe`, `test_clean`. Estado: sin comprobar.
  - `tests/test_features.py` (3): `test_extraer_variables_partida_conocida`, `test_solo_usa_las_n_primeras_jugadas`, `test_build_features_forma`. Estado: sin comprobar.
  - `tests/test_llm.py` (7): `test_build_prompt_incluye_los_datos`, `test_mock_responde_siempre_lo_mismo`, `test_get_client_por_defecto_es_mock`, `test_get_client_proveedor_desconocido_usa_mock`, `test_get_client_huggingface_sin_token_usa_mock`, `test_get_client_ollama`, `test_explain_no_rompe_si_la_ia_falla`. Estado: sin comprobar.
  - `tests/test_integracion.py` (1): `test_entrenar_guardar_cargar_y_predecir`. Estado: sin comprobar.
- [ ] Ojo: `pyproject.toml` pide Python ≥ 3.14. Si el `python3` del sistema es más antiguo o no tiene las dependencias, mejor usar `uv run pytest`.
- [ ] Registrar el marcador `integration` en `pyproject.toml` (`[tool.pytest.ini_options] markers = [...]`) para que pytest no muestre `PytestUnknownMarkWarning`.

## Documentación

- [ ] README.md: dice que la carga y limpieza están en `data.py`, pero el fichero se llama `load_data.py` (en el diagrama del pipeline, en la sección 1-2 y en "Estructura").
- [ ] README.md: indicar la **licencia** del dataset (ahora pone "pendiente de indicar").
- [ ] Decidir qué hacer con `src/chess_predictor/README.md`: está borrado en local, pero el borrado no se ha confirmado en git (hacer commit del borrado o recuperarlo).
- [ ] `pyproject.toml`: cambiar `description = "Add your description here"` por una descripción real.
- [ ] `pyproject.toml`: el email del autor es `...@MacBook-Pro-de-Marta.local`; poner uno real o quitarlo.
- [ ] `AI_USAGE.md`: el título es "Chess Predictor ♟️"; mejor algo como "Uso de IA" y ampliar un poco el contenido.

## Código

- [ ] `src/chess_predictor/__init__.py`: tiene la función `main()` de la plantilla de uv ("Hello from chess-predictor!"), que no se usa. Se puede borrar.
- [ ] `src/chess_predictor/cli.py`: ordenar los imports (`dotenv` está en medio de los de `chess_predictor`) y añadir una línea en blanco antes de `logger`.
- [ ] `src/chess_predictor/llm.py`: quitar las dos líneas vacías del principio y poner el comentario inicial como docstring, igual que en los otros módulos.

## Git / repositorio

- [ ] Añadir `.DS_Store` al `.gitignore` (ahora aparecen `.DS_Store` y `src/.DS_Store` sin seguimiento).
- [ ] Hacer commit de `requirements.txt` (el README lo menciona pero no está en el repo).
- [ ] Decidir si `.vscode/` se sube o se añade al `.gitignore`.
- [ ] Añadir `.pytest_cache/` al `.gitignore` (ahora no está ignorado de forma explícita; pytest crea su propio `.gitignore` dentro, pero mejor dejarlo claro).

## Próximos pasos (Proyecto III, según el README)

- [ ] API / app con endpoint de predicción (`load_model`, `predict`) y de explicación (`explain`, `get_client`).
- [ ] Mejorar el modelo: añadir el material de cada bando con la librería `chess` (solo cambia `features.py`) y comparar v1 vs. v2 con la curva de accuracy según N.
- [ ] Entrenar un modelo con jugadas + rating para medir cuánto aportan las jugadas por sí solas.
- [ ] CI: ejecutar los tests automáticamente en cada push.
- [ ] Despliegue y monitorización.
