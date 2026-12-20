# Guía del proyecto conversor-divisas

## Proyecto
- Herramienta CLI en Python desarrollada usando únicamente la librería estándar (sin dependencias externas).

## Estilo
- Escribir funciones pequeñas y claras.
- Usar nombres de identificadores y mensajes de error en español.

## Pruebas
- Toda funcionalidad nueva debe incluir pruebas unitarias con `unittest` en archivos `test_*.py`.
- Usar mocks para llamadas HTTP; las pruebas no deben depender de conexión a internet.
- Verificar siempre con `python -m unittest discover -v`.

## Seguridad
- Nunca exponer secretos, claves ni credenciales en el código o historial.
- No incluir archivos `.env` en el repositorio.

## Git
- Respetar estrictamente el alcance solicitado en cada tarea.
- No ejecutar `git commit` ni `git push`.
