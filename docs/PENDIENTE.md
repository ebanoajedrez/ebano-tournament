# Pendiente (fase 2 y 3)

## Fase 2 — torneo completo
- Inscripción pública por QR (autoinscripción de jugadores) y check-in por QR.
- Entrada de resultados por los propios jugadores con confirmación/validación del árbitro.
- Pantalla grande en el local (rotando emparejamientos, clasificación y próxima ronda).
- Ligas de club con calendario multi-jornada, actas por tablero.
- Premios y categorías (reparto de premios empatados, listas para entrega).
- Impresión/PDF de emparejamientos, clasificación, cuadro y tarjetas con QR (hoy se imprime desde el navegador).
- Importar lista FEDA y exportar informe FEDA; exportación TRF26 completa.
- Edición de emparejamientos manual con validación (C1/C2/C3, colores) y auditoría.
- Varios árbitros en red local con roles.
- Copias de seguridad automáticas y restauración desde la web.

## Fase 3 — avanzado
- Equipos (FIDE C.04.6, Team Swiss), Scheveningen, Keizer, eliminatorias.
- Cálculo de variación de Elo y normas GM/IM/WGM/WIM con informes.
- Secciones/categorías como torneos separados con ascensos.
- Estadísticas e histórico de jugadores del club.
- Validación de desempates contra TieBreakServer en un conjunto amplio de torneos reales.
- Aval FIDE del programa (opcional; para torneos puntuables basta el TRF).

## Deuda técnica conocida
- Desempates: la gestión de rondas no jugadas (C.07 §16) es aproximada; falta verificar contra TieBreakServer/gacrux y afinar la excepción Cut-1 (§16.5).
- La liga a 4 jugadores a doble vuelta no puede evitar que una pareja repita color en las dos partidas (se prioriza no repetir 3 seguidas).
- Falta un QR «por jugador» en su ficha pública.
- La página de «próxima ronda» puede mostrar la ronda en juego mientras se introducen resultados.
- Los nombres FIDE se muestran tal cual vienen («APELLIDOS, Nombre»).
