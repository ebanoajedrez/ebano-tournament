# Decisiones de diseño (ÉbanoTournament)

Tomadas con el usuario el 19 de diciembre de 2026:

1. **Alcance inicial**: suizo (FIDE holandés) y liga individual. Equipos, Keizer y eliminatorias, fase 2/3.
2. **Motor de emparejamiento**: bbpPairings v6.0.0 (Apache-2.0), oficial FIDE 2026, empaquetado como binario. No se reimplementa el holandés. La liga (Berger) y los desempates sí son propios.
3. **Licencia**: GPL-3.0-or-later. Publicación en GitHub bajo el club Ébano.
4. **Nombre**: ÉbanoTournament.
5. **Inscripción**: al escribir apellidos y nombre se busca en la lista FIDE y se autocompletan nombre, ID, federación, título, Elo clásico/rápido/blitz y año de nacimiento (como en ÉbanoTraining). Caché local para consultas sin conexión. Alta manual disponible siempre.
6. **Categorías**: sub-8…sub-18 (por año natural del torneo), absoluto, veteranos +50 y +65, femenino, y tramos de Elo (sub-2000, sub-1800, sub-1600, 2000+, 2200+, sin Elo).
7. **Publicación**: páginas públicas por token con QR: inscritos, ronda (y rondas anteriores), clasificación general, clasificación por tipo de jugador, clasificación tras cada ronda, próxima ronda, ficha de jugador y cuadro cruzado. La app sirve esas páginas en la red local (sin Internet) y, opcionalmente, las expone en Internet con un túnel Cloudflare temporal.
8. **Arquitectura**: Python + FastAPI + SQLite + plantillas Jinja2; servidor local que se abre en el navegador; empaquetado con PyInstaller para Windows y Linux (mismos datos y código).
9. **Sistema de torneo**: al crear el torneo se piden tipo, fechas, rondas, ritmo, lugar, color inicial y desempates (orden de la lista = prioridad). Editable mientras no empiece.
10. **Privacidad**: el modo por defecto es local (sin nube). El enlace público solo se abre si el árbitro lo pide.
