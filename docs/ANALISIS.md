# Aplicación para arbitrar torneos de ajedrez — Análisis previo

Fecha: 19 de diciembre de 2026
Objetivo: analizar en profundidad el problema (tipos de torneo, emparejamientos, colores, desempates, inscripción, publicación con QR) y valorar los programas que ya existen, antes de decidir qué construimos.

> Resumen de la recomendación al final del documento. Todo lo normativo está referido a las reglas FIDE **vigentes desde el 1 de febrero de 2026** (sistemas suizos, C.04) y **desde el 1 de marzo de 2026** (desempates, C.07).

---

## 1. Qué hace realmente un árbitro (flujo de trabajo)

Un programa de arbitraje no es solo “un emparejador”. El ciclo real de un torneo es:

1. **Convocatoria y reglamento**: sistema, número de rondas, ritmo, fechas, desempates, premios, categorías, si es puntuable FIDE/FEDA, cuota.
2. **Inscripción**: recoger jugadores con nombre, ID FIDE/FEDA, club, federación, año de nacimiento, Elo (estándar/rápido/blitz), categoría, contacto, solicitud de byes, pago.
3. **Cierre y check-in**: confirmar quién se presenta, admitir entradas tardías, excluir no presentados (FIDE C.04.2 §4.1: quien no confirma antes del sorteo queda excluido salvo decisión del árbitro).
4. **Orden inicial y TPN** (C.04.2 §2): ordenar por fuerza (Elo), título FIDE (GM-IM-WGM-FM-WIM-CM-WFM-WCM) y alfabéticamente; asignar dorsal (Tournament Pairing Number). Los TPN son provisionales hasta cerrar la lista por entradas tardías; no se cambia un TPN por corrección después de emparejar la 4.ª ronda.
5. **Sorteo / primera ronda**: en suizo se empareja según el sistema (el primer emparejamiento del holandés es top-half contra bottom-half, con colores por regla); en liga se sortea el orden de la tabla Berger y los colores.
6. **Cada ronda**:
   - Recoger **byes solicitados**, retiradas y reincorporaciones.
   - **Emparejar** la ronda (automático y, si hace falta, ajuste manual justificado).
   - **Publicar** emparejamientos (mesas, blancas/negras) — aquí entra el QR.
   - **Introducir resultados** (1-0, ½-½, 0-1, incomparecencias, aplazados; en liga, puntos de mesa y de tablero).
   - **Calcular clasificación y desempates** y publicarlos.
   - Corregir errores de resultado/color/rating notificados en plazo (C.04.2 §4.3: afectan a la siguiente ronda; si se detectan después, solo al informe de Elo).
   - Los emparejamientos publicados **no se cambian** salvo las excepciones tasadas (C.04.2 §4.4: cruce repetido por error, reglamento que lo permita, dos jugadores sin rival que se ponen de acuerdo, entrada tardía con cambios mínimos consentidos, circunstancias imprevisibles en las mesas altas de la última ronda).
7. **Cierre**: clasificación final con desempates, premios y categorías, cuadro cruzado, **informe TRF** para Elo FIDE/FEDA, memoria del torneo, publicación web.

**Consecuencia para el diseño**: la aplicación debe cubrir el ciclo entero, pero el núcleo duro —y lo que más errores provoca— son tres piezas: **emparejamiento conforme a FIDE**, **asignación de colores** y **desempates con byes/incomparecencias**. Todo lo demás (inscripción, QR, impresión) es lo que marca la diferencia de facilidad de uso.

---

## 2. Tipos de torneos y sistemas de emparejamiento

### 2.1 Sistemas FIDE (suizo) — C.04

| Sistema | Norma | Cuándo se usa | Notas |
|---|---|---|---|
| **Holandés (Dutch)** | C.04.3 | Estándar FIDE por defecto; casi todos los torneos puntuables | Complejo (criterios C1–C21 en la versión 2026). Es el que usan Swiss-Manager, Vega (motor JaVaFo), ChessManager, UTU Swiss… |
| **Dubov** | C.04.4.1 | Alternativa histórica (adoptada por FEDA/Rusia en su día) | Implementado en Vega |
| **Burstein** | C.04.4.2 | Alternativa; usado en América y España en varios circuitos | Implementado en Vega y bbpPairings |
| **Lim** | C.04.4.3 | Alternativa | Implementado en Vega |
| **Suizo a doble partida** (doble suizo, ida y vuelta) | — | Clubes pequeños, torneos de fin de semana | Cada ronda se juegan dos partidas contra el mismo rival, una con cada color; se puede emparejar por puntos de partida o de encuentro |
| **Equipos (Team Swiss)** | C.04.6 | Ligas y copas por equipos, escolares | Empareja equipos; puntuación por puntos de encuentro (MP) y de tablero (GP); orden de tableros |
| **Acelerados (Baku, Haley…)** | C.04.7 (Baku) | Torneos grandes con muchos premios por arriba | Puntos virtuales a la mitad alta durante las primeras rondas; debe anunciarse en el reglamento |

Reglas básicas comunes a todo suizo (C.04.1): número de rondas fijado; **no repetir rival**; si el número de jugadores es impar, uno recibe **bye de emparejamiento (PAB)** con puntos de victoria y sin color; **nadie recibe dos PAB** ni PAB si ya obtuvo puntos de victoria sin jugar; emparejar por puntuación; **diferencia de colores nunca > ±2**; **nunca tres veces seguidas el mismo color** (con las excepciones propias de cada sistema); a igualdad de colores, alternar; reglas **transparentes y explicables**; y reproducibles: dos árbitros o dos programas aprobados deben llegar a los mismos emparejamientos.

### 2.2 Liga / todos contra todos (round robin)

- **Liga simple**: cada jugador contra todos. Con *n* jugadores, *n−1* rondas si *n* es par; si es impar, *n* rondas con un descanso por ronda (bye de 0 puntos o los que diga el reglamento).
- **Liga a doble vuelta**: ida y vuelta, *2(n−1)* rondas; cada pareja juega una vez con cada color (local/visitante).
- **Tablas Berger**: calendario prefijado (algoritmo de círculo) que garantiza alternancia razonable de colores; en doble vuelta se invierten colores. Es lo que hay que implementar para ligas de club.
- **Liga por equipos**: encuentros con varios tableros; puntuación de encuentro (2-1-0 o 3-1-0) y de tableros; actas por tablero; alineaciones.
- **Sistemas relacionados**: **Scheveningen** (un equipo contra otro en todas las rondas), **Keizer** (suizo con puntuación por rating, típico de clubes), **eliminatoria** (knock-out simple/doble), **cuadrantes/quads**, **escalera (ladder)**, **arena** (online).
- En liga los desempates tipo Buchholz **no se usan** (C.07 §8): se usan puntos, encuentro directo, número de victorias, Sonneborn-Berger, Koya (puntos contra rivales que hicieron ≥50 %), etc.

### 2.3 Otras clasificaciones útiles

- **Por ritmo**: clásico, rápido, blitz (listas de Elo distintas).
- **Por ámbito**: club, escolar, federativo, FIDE (hay que exportar TRF y usar sistema FIDE).
- **Por puntuación**: 1-½-0 habitual; ligas con 3-1-0; escolares con puntos por partida; torneos con bonificaciones.
- **Por categorías**: sub-8/10/12/14/16/18, veteranos, femenino, por Elo, por club; los premios por categoría salen de la misma clasificación filtrando.

**Decisión de alcance recomendada**: MVP con **suizo holandés** + **liga simple/doble** (individuales). Equipos, Keizer y eliminatoria en una fase posterior.

---

## 3. Emparejamiento suizo: qué exige el holandés de 2026

No conviene reimplementar el holandés desde cero sin necesidad. La versión **2026** (C.04.3, en vigor desde el 1-2-2026) endureció criterios y cambió emparejamientos respecto a la anterior; la propia FIDE publica ejemplos anotados (*Annotated Dutch 2026*, *Mastering the Dutch 2026*).

Esquema del algoritmo:

1. **Grupos de puntuación** de mayor a menor; se empieza por el grupo alto.
2. Cada grupo se divide en **bracket** homogéneo (mismo punto) o heterogéneo (con jugadores bajados del grupo anterior: MDP, *moved-down players*).
3. Se forman dos subgrupos **S1** (mitad alta, o los MDP que toquen) y **S2** (resto), y se prueban **emparejamientos** S1 contra S2 mediante **transposiciones** (cambios de orden dentro de S2) y **exchanges** (intercambios de jugadores entre S1 y S2), en un orden lexicográfico definido.
4. Se aplican los **criterios en orden de prioridad**:
   - **Absolutos**: C1 no repetir rival; C2 no segundo PAB; C3 dos no-cabeza-de-serie con la misma **preferencia absoluta de color** no se enfrentan.
   - **C4** debe existir siempre emparejamiento completo; **C5** el PAB va al de menor puntuación.
   - **De calidad** (C6–C21): minimizar bajadas (C6), minimizar la puntuación de los que bajan (C7), asegurar que el bracket siguiente sigue siendo válido (C8), minimizar partidas no jugadas del que recibe PAB (C9), evitar diferencias de color > +2 o < −2 y tres colores seguidos a los cabeza de serie y sus rivales (C10, C11), minimizar incumplimientos de preferencia de color (C12) y de preferencia fuerte (C13), no reincidir en bajadas/subidas (C14–C17) y minimizar diferencias de puntuación en las reincidencias (C18–C21).
5. Los no emparejados del bracket **bajan** al siguiente (downfloat); en el último, si sobra uno, recibe el PAB.
6. Se asignan **colores** según las reglas de color del sistema (§5 del C.04.3).

**Preferencia de color** (C.04.3 §1.7):
- **Absoluta**: diferencia de colores > +1 o < −1, o mismo color en las dos últimas partidas jugadas. Preferencia a blancas si diferencia < −1 o las dos últimas fueron negras; a negras si > +1 o las dos últimas fueron blancas.
- **Fuerte**: diferencia +1 (pide negras) o −1 (pide blancas).
- **Suave**: diferencia 0; prefiere alternar respecto a la última partida.
- Quien no ha jugado aún no tiene preferencia: se concede la del rival.

**Color history con rondas no jugadas** (C.04.2 §3.4): solo cuentan las partidas jugadas; los huecos («u») se recolocan al final de la secuencia. Ej.: `BWBuW` se trata como `uBWBW`.

**Byes y ausencias**: PAB no da color; el bye solicitado de medio punto o cero no empareja; retirado no vuelve a emparejarse; entrada tardía se admite con TPN provisional y empieza a emparejarse cuando llega (C.04.2 §2.4, §3.2–3.3).

**Implicación técnica**: un motor holandés correcto es un problema de búsqueda combinatoria con desempates y prioridades muy finos. Es la parte donde más fácil se cuela un fallo sutil (por eso los programas comerciales presumen de “FIDE approved”). Estrategia sensata: **usar un motor ya validado** (ver §6) y concentrar nuestro esfuerzo en el resto de la aplicación.

---

## 4. Orden inicial, inscripción y gestión de jugadores (la parte de “que sea fácil”)

Requisitos para inscribir rápido y sin errores:

- **Importar listas oficiales**: fichero de ratings FIDE (estándar, rápido, blitz; se descarga del portal FIDE), lista FEDA/nacional, o búsqueda online si hay internet. Autocompletar Elo, título, federación y ID.
- **Pegar desde Excel/CSV/TSV**: pegar directamente celdas (nombre, ID, Elo, club, año) y mapear columnas; detección de duplicados por ID o por nombre+año.
- **Alta manual ultrarrápida**: un solo campo “Nombre, Elo, club” que se parsea; teclado, sin ratón.
- **Alta por QR (autoinscripción)**: el jugador escanea un QR, rellena formulario (o confirma sus datos precargados), el árbitro solo acepta. Reduce muchísimo el trabajo de mesa.
- **Datos calculados**: categoría de edad según temporada, veterano, sexo si se pide, club/federación, Elo a usar (FIDE > FEDA > estimado), estado de pago, solicitudes de bye por ronda.
- **Check-in**: marcar presentes (uno a uno, por búsqueda o escaneando un QR personal); los no presentes quedan fuera del emparejamiento (FIDE §4.1).
- **Gestión de retiradas/reincorporaciones y entradas tardías** con su efecto en TPN (provisional hasta cerrar lista) y en puntos.
- **Lista de jugadores siempre visible** con búsqueda instantánea, edición en línea y “deshacer”.

---

## 5. Desempates (C.07, en vigor desde el 1-3-2026)

El reglamento debe fijar **la lista ordenada de desempates antes del torneo**; si falta, el árbitro jefe la completa antes de empezar (C.07 §4.1). Cuando se agota la lista, se sortea (salvo que el reglamento diga que no se deshace el empate). Tipos: A (solo partidas entre empatados), B (resultados propios), C (resultados de rivales, se calculan al final), D (datos previos de rivales, como Elo, calculables al publicar emparejamientos) o combinación.

### 5.1 Desempates individuales (lista oficial abreviada)

| Nombre | Sigla | Tipo | Cómo se calcula |
|---|---|---|---|
| Encuentro directo | DE | A | Puntos de los empatados entre sí (solo partidas entre ellos) |
| Número de victorias | WIN | B | Rondas en que se obtuvieron puntos de victoria (jugando o no) |
| Partidas ganadas | WON | B | Victorias sobre el tablero |
| Partidas con negras | BPG | B | Partidas jugadas con negras (como criterio de sorteo/desempate) |
| Victorias con negras | BWG | B | Victorias jugando con negras |
| Puntuación progresiva | PS | B | Suma de la puntuación tras cada ronda |
| Rondas jugadas (REP) | REP | B | Rondas menos byes de ½, byes de 0 e incomparecencias |
| Puntos estándar | STD | B | Victorias frente al rival programado + ½ tablas |
| Dorsal (TPN) | TPN | B | Orden por dorsal (ascendente o descendente) |
| **Buchholz** | BH | C | Suma de las puntuaciones finales de los rivales |
| **Buchholz mediano / Cut-1 / Cut-2 / Median-1 / Median-2** | BH-C1, BH-C2, BH-M1, BH-M2 | C | BH quitando el peor (y/o el mejor) valor(es) |
| Buchholz medio de rivales | AOB | CC | Media del BH de los rivales |
| Fore Buchholz | FB | D | BH calculado como si las partidas de la última ronda pendientes fueran tablas |
| **Sonneborn-Berger** | SB | BC | Suma de (puntuación final del rival × puntos contra él); con modificadores Cut-1/Cut-2 |
| Koya (liga) | KS | BC | Puntos contra rivales que lograron ≥ 50 % |
| Media de Elo de rivales | ARO | D | Media de Elo de los rivales (redondeada) |
| TPR / PTP / APRO / APPO | — | DB/DC | Rendimiento del torneo y variantes (no se recomiendan con no jugadores sin Elo) |
| Elo | RTNG | B | Orden por Elo |

Notas importantes:
- Los desempates **basados en Elo se eliminan de la lista si hay jugadores sin Elo**, salvo regla publicada; no se recomiendan si un jugador puede tener más de un Elo durante el torneo (C.07 §10).
- **Buchholz y SB no se usan en liga** (C.07 §8).
- En suizo, las **rondas no jugadas** tienen reglas específicas (C.07 §16): se clasifican en categorías (PAB/bye de punto, victoria por incomparecencia, bye solicitado intermedio, derrota por incomparecencia, bye solicitado al final) y se ajustan para el cálculo del oponente (las de la última categoría se tratan como tablas) y para el propio cálculo (rival ficticio con la puntuación propia, con topes). El modificador **Cut-1 tiene una excepción** (§16.5): si hay rondas no jugadas, se corta la aportación más baja de esas rondas si no es inferior al valor menos significativo. Este detalle es donde más implementaciones fallan.

### 5.2 Listas típicas (para plantillas de la app)

- **Suizo de club (recomendada por defecto)**: 1) BH-C1, 2) BH, 3) SB, 4) DE, 5) victorias con negras (BWG) o partidas con negras (BPG), 6) PS. (Verificar el orden según el reglamento de la federación; debe poder editarse y quedar fijado antes de la ronda 1.)
- **Suizo escolar**: 1) DE, 2) BH-C1, 3) BH, 4) PS, 5) WIN.
- **Liga**: 1) puntos de encuentro, 2) puntos de tablero (si aplica), 3) DE, 4) SB, 5) Koya, 6) victorias.
- **Equipos**: MP, GP, ESB (Sonneborn-Berger extendido), EDE, SSSC, board count, top board, bottom board.

La app debe mostrar la **rejilla de desempates** por jugador y permitir **simular** qué pasa si se cambia un resultado o el orden de desempates (muy útil para premios y reclamaciones).

---

## 6. Programas existentes: valoración

### 6.1 Programa de escritorio (los “clásicos” de árbitros)

| Programa | SO | Precio (oct-2026) | Licencia | Emparejamientos | Desempates | Publicación / QR | TRF / Elo | Valoración |
|---|---|---|---|---|---|---|---|---|
| **Swiss-Manager** (Heinz Herzog) | Windows | 150 € completo; 75 € light (suizo ≤ 60 jugadores/11 rondas) | Propietaria, vitalicia | Suizo holandés (motor JaVaFo), round robin, equipos, suizo de equipos; hasta 2.000 jugadores/23 rondas | Amplia | Publicación directa a **chess-results.com** (gratuito), listas HTML/Excel; QR a través de chess-results | TRF FIDE | El estándar de facto en España y en FIDE. Fiable, pero **interfaz anticuada**, solo Windows, y dependes de chess-results/Internet para lo “bonito” (QR, móvil) |
| **Vega / VegaTeam / Orion** (Luigi Forlano) | Windows, macOS, Linux, Raspberry Pi (Java) | Linux **gratis** sin límites; Windows/macOS gratis hasta 20 jugadores, luego ~50 € único | Propietaria | Holandés (JaVaFo), Dubov, Burstein, Lim, USCF; round robin hasta 24; Baku; equipos con Orion | Amplia | **VegaResult** con **código QR** para clasificaciones/emparejamientos; integración con **info64.org** (FEDA); web FTP propia | TRF FIDE, FEDA, FSR, ECF, DWZ, etc. | **Adoptado por la FEDA** (info64). Multiplataforma real, muy usado en España e Italia. Interfaz tipo formulario, poco “web”, requiere Java |
| **UTU Swiss** (Neil Hayward) | Windows | ~50 £ único | Propietaria | Holandés, round robin, equipos; enfoque ECF | Amplia | Servicio de resultados, publicación online | FIDE, ECF | Muy extendido en Reino Unido. Solo Windows, interfaz de los 2000 |
| **SwissSys** (Thad Suits) | Windows | 99 $ (edición FIDE-only 49 $) | Propietaria | Suizo FIDE con **bbpPairings**, USCF, round robin, quads, ladder, equipos | Amplia (USCF/FIDE) | ChessRoster (inscripción online, resultados en vivo) | FIDE, USCF | Motor moderno (bbpPairings), pero cerrado y orientado a EE. UU. |
| **WinTD** | Windows, macOS | ~100 $ | Propietaria | Suizo, round robin | Amplia | Limitada | USCF/FIDE | Veterano; cada vez menos usado |
| **Swiss-Chess** (F.-J. Weber) | Windows | 125 € | Propietaria | Suizo, round robin, eliminatoria, Keizer, Amsterdam, Scheveningen, equipos/ligas | Amplia (incl. Berliner) | Publicación web propia | DWZ, FIDE | Muy usado en Alemania y para ligas; cerrado, solo Windows |
| **SwissMaster** | Windows | — | Propietaria (Real Federación Holandesa) | Holandés | — | — | FIDE | FIDE-endorsed, poco usado fuera de Países Bajos |
| **TournamentService** (Noruega) | Web/escritorio | — | Propietaria | Holandés (JaVaFo) | — | — | FIDE | FIDE-endorsed; nicho nórdico |
| **Chess Online (COPP)** | Windows/web | — | Propietaria | Holandés (JaVaFo) | — | — | FIDE | FIDE-endorsed (Rusia/ajedrez escolar) |
| **Tornelo** | Navegador | Gratis si no hay cuotas; cobra si se recauda | SaaS | Holandés, suizo, round robin, equipos, escolares | Amplia | **Muy fuerte**: enlaces/QR en vivo, inscripción y pagos online, app para jugadores | FIDE | Lo más moderno en experiencia de usuario; requiere Internet y confianza en el proveedor |
| **ChessManager** (Tomasz Żyźniewski) | Navegador | Gratis / **49 €/año** premium | SaaS | Suizo (JaVaFo), doble suizo, round robin, equipos | Amplia, personalizable | **Muy fuerte**: inscripción online, pagos, SMS con emparejamientos, página pública | TRF, PGN, CSV | FIDE-endorsed; probablemente el SaaS más pulido y usado en Europa; requiere internet |
| **chess-results.com** | Navegador | Gratis | Servicio (no es programa de emparejamiento) | — | Muestra las del programa | **Estándar de facto** de publicación en vivo; QR; clasificaciones, rondas, jugadores | Importa TRF de muchos programas | Casi todo árbitro español publica aquí; no arbitra |

FIDE mantiene una **lista de programas avalados (endorsed)** en `tec.fide.com/endorsement`: Vega, SwissSys, SwissMaster, Swiss-Manager, Swiss-Chess, UTU Swiss, ChessManager, STOP, TournamentService, Tornelo, Chess Online. **Sharly Chess, bbpPairings, ChessPairings.org o Jaquea no aparecen (aún) como programas completos avalados**, aunque usen motores conformes a las reglas 2026. Para torneos puntuables FIDE conviene ser consciente de esto: la vía práctica es usar un programa avalado o exportar TRF para que el informe se genere desde uno avalado.

### 6.2 Software libre / open source (muy relevante)

| Proyecto | Licencia | Qué es | Estado |
|---|---|---|---|
| **Sharly Chess** (antes Papi-web) | **AGPL-3.0** | Aplicación completa de arbitraje en Python: suizo holandés FIDE, round robin, knock-out, Keizer, equipos (C.04.6), desempates FIDE, normas GM/IM, premios, TRF26, pantallas en vivo, entrada de resultados por tablets/móviles, QR, red local **sin Internet**, Windows/macOS/Linux, inglés/francés | **Muy maduro y activo (v5.3.x, dic-2026)**. Es el “competidor libre” a batir: cubre muchísimo más que un MVP |
| **bbpPairings** | Apache-2.0 (C++) | Motor de emparejamiento suizo: holandés (reglas 2026), Burstein; interfaz tipo CLI sobre TRF; portable Win/Linux/macOS | Referencia de facto del holandés 2026; lo usan SwissSys y ChessPairings |
| **JaVaFo** | Gratuito (Java) | Motor holandés clásico usado por Vega, Swiss-Manager, ChessManager… | Muy probado, pero ligado a Java |
| **py4swiss** | MIT (Python) | Implementación Python del holandés/Burstein inspirada en bbpPairings; CLI y paquete | Joven (2025), útil si se quiere todo en Python |
| **TieBreakServer / gacrux** | MIT (Python) | Cálculo de desempates FIDE (C.07) y comprobador de emparejamientos sobre TRF/JSON | Muy útil como **oráculo de pruebas** |
| **trfparse** | MIT (Python) | Leer/escribir TRF16/TRF26 | Útil para interoperar |
| **caissify-pairings** | — | Motores de emparejamiento en Python (dutch, etc.) | Reciente |
| **ChessPairings.org** | Web gratuita (motores libres) | Gestión de torneos en navegador: suizo (holandés/Dubov/Burstein/Lim), round robin, 28 desempates, TRF, páginas públicas, inscripción online, base de datos FIDE | Gratis, sin instalar, en español; requiere internet |

### 6.3 Aplicaciones web modernas y nicho escolar

- **Jaquea** (español): suizo (holandés/Dubov/Burstein), liga, eliminatoria, pantalla en directo, enlace o **QR** para ver mesas/resultados/clasificación; sin instalar; app Android; gratis/por confirmar. Orientado a club y torneos escolares.
- **ChessHost, EasyPair, Chess67, ChessMars, Chess Caddy**: web/apps gratuitas o freemium con inscripción por QR, emparejamientos y clasificación en vivo, pantallas. Buena UX, pero dependen de la nube del proveedor y no suelen exportar TRF FIDE completo.

### 6.4 Conclusión de la valoración

1. **Nadie ofrece hoy**: programa **local, offline, multiplataforma real (Windows + Linux), en español, con instalación trivial, y a la vez QR de clasificación/emparejamientos/próximas rondas sin depender de Internet**. Los que tienen QR (Tornelo, ChessManager, chess-results, Jaquea, ChessHost) son cloud; los de escritorio (Swiss-Manager, Vega) tienen QR solo a través de sus webs o servicios.
2. **Sharly Chess ya hace casi todo** (y es libre), pero es una aplicación grande, de configuración densa, en inglés/francés, orientada a árbitros con experiencia; su modelo es “servidor local + navegador”. Nuestro valor no puede ser “hacer lo mismo”: debe ser **simplicidad radical para el club/escuela**, en español, con QR y flujo guiado.
3. **Reutilizar motores**: implementar el holandés 2026 desde cero es alto riesgo (la FIDE cambió criterios este año). Lo correcto es **empaquetar bbpPairings** (Apache-2.0, mismo motor que usa SwissSys), implementar nosotros liga (Berger), manual y desempates propios validados contra TieBreakServer, y exportar/importar TRF26.
4. Los precios de referencia (Swiss-Manager 150 €, Vega 50 € Windows / gratis Linux, UTU 50 £, SwissSys 99 $) indican que hay disposición a pagar poco por una herramienta fiable, pero un club pequeño valora más **cero coste, cero instalación y que los padres vean la clasificación con un QR**.

---

## 7. Qué debe hacer nuestra aplicación (requisitos priorizados)

### 7.1 Imprescindibles (MVP)

1. **Torneo suizo** (holandés FIDE 2026) y **liga** simple/doble; configuración de rondas, ritmo, fechas, puntos.
2. **Inscripción rápida**: pegar CSV/Excel, importar lista FIDE, alta manual en una línea, búsqueda instantánea, duplicados, categorías, byes, check-in, retiradas/entradas tardías.
3. **Rondas**: emparejar con un clic (motor), PAB automático, bye solicitado, ajuste manual **validado y auditado** (aviso si vulnera C1/C2/C3 o colores; registro de quién y por qué), publicación de emparejamientos (mesas y colores).
4. **Resultados**: entrada por teclado ultrarrápida (0/1/½/W/O/F), corrección con historial, incomparecencias.
5. **Clasificación**: puntuación, desempates configurables (lista ordenada guardada en el torneo), cuadro cruzado, filtros por categoría/club, emparejamientos de cada ronda, historial de colores.
6. **QR y web local**:
   - El portátil del árbitro hace de **servidor en la red Wi-Fi del local** (funciona sin Internet).
   - Páginas responsive: `/clasificacion`, `/ronda/N` (emparejamientos), `/proximas` (próximas rondas: rival, color, mesa, hora), `/jugador/ID` (sus mesas y colores), `/cuadro`, `/horario`.
   - **QR** en PDF y en pantalla: un QR general del torneo, uno por ronda y opcionalmente uno por jugador (tarjeta con su QR). Si el móvil no está en la red, se puede activar publicación en Internet (fase 2).
   - Modo **pantalla grande** para el local (rota automáticamente entre emparejamientos y clasificación).
7. **Impresión/PDF**: listado de emparejamientos, clasificación, cuadro cruzado, actas, etiquetas/tarjetas con QR.
8. **Datos**: SQLite local, copia automática, importar/exportar torneo (JSON/TRF26).
9. **Instalación**: Windows (instalador o ejecutable portable, sin administrador) y Linux (AppImage o paquete .deb); sin dependencias externas (nada de Java ni servidores).
10. **Interfaz en español** y lenguajes claros (nada de jerga FIDE sin explicar).

### 7.2 Importantes (fase 2)

- Multi-torneo y multi-árbitro en red local (varios puestos, roles).
- **Liga de club** con calendario, local/visitante, actas por tablero, puntuación MP/GP, clasificación por equipos.
- Equipos (suizo de equipos C.04.6) y Scheveningen.
- Inscripción pública por QR (formulario) y check-in por QR; entrada de resultados por los jugadores con confirmación del rival (con PIN o validación del árbitro).
- Premios y categorías (cálculo automático, reparto de premios empatados), listados para entrega.
- Exportación a **chess-results.com** / TRF para FIDE/FEDA, importación de listas FEDA.
- Publicación opcional en Internet (snapshot estático o subida a chess-results/web propia) manteniendo el modo offline como principal.
- Impresión de tarjetas de mesa, calendario de liga, actas.

### 7.3 Deseables (fase 3)

- Equipos avanzado, Keizer, eliminatorias, torneos escolares por categorías.
- Cálculo de variación de Elo, normas GM/IM/WGM/WIM e informes.
- Torneos con secciones múltiples y ascensos/descensos entre grupos.
- Historial de jugadores del club, estadísticas, ranking interno.
- Sincronización opcional entre dispositivos (portátil + tablet en mesa de resultados).

---

## 8. Arquitectura propuesta (Windows + Linux, instalación sencilla)

### 8.1 Enfoque: aplicación web local empaquetada

- **Backend**: Python 3.12 + **FastAPI** + SQLAlchemy + **SQLite**.
- **Frontend**: HTML/CSS/JS moderno servido por el propio backend (sin Node en ejecución), responsive para móvil; plantillas para pantalla grande.
- **Ejecución**: al abrir la app se levanta el servidor en `127.0.0.1:8080` y se abre el navegador (o ventana embebida opcional). En el local, se habilita la IP LAN (`0.0.0.0`) para que los móviles entren por Wi-Fi.
- **Empaquetado**:
  - Windows: **PyInstaller** + **Inno Setup** (instalador) o ZIP portable; un solo `.exe`.
  - Linux: **AppImage** (sencillo, sin root) y `.deb` opcional.
  - Mismo código, sin dependencias (bbpPairings compilado para cada SO y empaquetado como recurso).
- **Por qué no Electron/Tauri**: Electron pesa 120 MB y requiere Node; Tauri exige Rust y WebView del sistema (en Linux depende de webkit2gtk). Python + navegador es el mismo modelo que Sharly Chess (probado), más ligero de mantener para este equipo.

### 8.2 Piezas clave

- **Emparejamiento**:
  - Suizo holandés 2026: **bbpPairings** (binario CLI empaquetado; licencia Apache-2.0). Leer/escribir TRF y traducir a nuestro modelo.
  - Burstein: el mismo bbpPairings.
  - Liga y doble liga: generador **Berger** propio con asignación de colores y local/visitante.
  - Manual: editor con validación y aviso de incumplimientos, registro de auditoría.
- **Desempates**: motor propio (C.07 2026) con tests contra **TieBreakServer/gacrux** y contra los ejemplos de la FIDE; soporte de modificadores y reglas de rondas no jugadas (C.07 §16). Empezar por BH, BH-C1/C2, SB, DE, PS, WIN, WON, BPG, BWG, ARO, TPN.
- **Colores**: asignación del motor; en liga, por tabla Berger; visualización clara de historial y preferencias.
- **TRF**: import/export **TRF26** (y lectura TRF06/16) para FIDE/FEDA y para intercambio con Swiss-Manager/Vega/chess-results. Evaluar `trfparse` (MIT) como base.
- **QR**: librería `segno` (puro Python, SVG/PNG); impresión en PDF con ReportLab/WeasyPrint; enlace con la IP LAN o nombre mDNS (`arbitro.local`).
- **Datos**: SQLite + migraciones; exportación e importación de torneo en JSON; copias de seguridad automáticas.

### 8.3 Riesgos técnicos y mitigación

| Riesgo | Mitigación |
|---|---|
| Holandés 2026 mal implementado | No implementar; usar bbpPairings; validar con el *pairing checker* de gacrux y los ejemplos FIDE |
| Desempates con byes/incomparecencias | Tests exhaustivos con casos C.07 §16 y comparación con TieBreakServer |
| Móviles sin acceso al servidor local | Instrucciones claras (misma Wi-Fi/hotspot), QR que lleva la IP; en fase 2 publicación opcional en Internet con un clic |
| Firewall de Windows bloqueando el puerto | Instalador añade regla; aviso guiado en primer arranque; alternativa: hotspot del portátil |
| Alcance infinito (equipos, normas, premios) | Fases cerradas; MVP estricto; cada fase se decide antes de empezar |
| Puntualidad FIDE (programa avalado) | Exportar TRF26 para informe FIDE; considerar aval FIDE más adelante si el club lo necesita |
| Windows antiguo / permisos | Instalador por usuario en `%LOCALAPPDATA%`, portable sin admin |

### 8.4 Licencia y publicación

- **GPL-3.0** (coherente con Planilla2PGN; o AGPL-3.0 si se publica como servicio web) y publicación en GitHub bajo el club Ébano, con documentación en español (instalación, manual del árbitro, guía rápida de torneo).
- Nombre propuesto (a decidir): *Árbitro Ébano*, *Mesa 1*, *Reglamento*, *El Árbitro*…

---

## 9. Fases propuestas

| Fase | Contenido | Resultado |
|---|---|---|
| **0. Decisiones** | Este análisis: validar alcance, nombre, licencia, si se usa bbpPairings y si se necesita salida FIDE | Documento de acuerdo |
| **1. MVP club** | Alta rápida/CSV/FIDE, suizo holandés (bbp), liga Berger, rondas, resultados, colores, BYE/PAB/retiradas, desempates básicos, clasificación, **QR + web local** (clasificación, ronda, próximas, jugador), PDFs, TRF, instalador Win/Linux | Aplicación usable en un torneo de club real |
| **2. Torneo completo** | Multi-torneo, categorías y premios, liga de club con calendario/actas, autoinscripción y check-in QR, entrada de resultados por jugadores, pantalla grande, publicación opcional en Internet, importación FEDA, copias | Sustituye al programa actual del club para torneos y ligas |
| **3. Avanzado** | Equipos (C.04.6), Keizer, eliminatorias, normas/Elo, secciones, estadísticas | Herramienta federativa |

Cada fase se cierra con pruebas con el motor de pruebas (TRF de torneos reales) y una demo en el club.

---

## 10. Decisiones que hay que tomar antes de programar

1. **Alcance del MVP**: ¿suizo + liga individual, o hace falta equipos desde el principio?
2. **Nombre y licencia** (propongo GPL-3.0 e inglés/español en la interfaz, publicación en GitHub del club).
3. **Motor de emparejamiento**: aceptar bbpPairings empaquetado (mi recomendación) o intentar implementación propia en Python (más lento y arriesgado).
4. **Torneos puntuables FIDE/FEDA**: ¿basta exportar TRF26 o se requiere que la app figure como avalada? (El aval FIDE es un proceso formal; para club no es necesario.)
5. **Publicación en Internet**: ¿solo red local con QR (privacidad y cero costes) o también enlace público opcional?
6. **Datos de jugadores del club**: ¿partimos de una base existente (Excel, chess-results, FEDA) para precargar?

---

## 11. Fuentes consultadas

- FIDE Handbook, *C.04.1 Basic rules for Swiss Systems* (1-2-2026) — https://handbook.fide.com/chapter/C0401202507
- FIDE Handbook, *C.04.2 General handling rules for Swiss Tournaments* (1-2-2026) — https://handbook.fide.com/chapter/GeneralHandlingRulesForSwissTournaments202602
- FIDE Handbook, *C.04.3 FIDE (Dutch) System* (1-2-2026) — https://handbook.fide.com/chapter/C0403202602
- FIDE Tech, *Annotated Pairing Rules for the FIDE (Dutch) System, 2026 Edition* y *Mastering the Dutch 2026* — https://tec.fide.com/
- FIDE Handbook, *C.07 Play-Off and Tie-Break Regulations* (1-3-2026) — http://handbook.fide.com/chapter/TieBreakRegulations032026
- FIDE Endorsed Programs — https://tec.fide.com/endorsement/ y anexo C.04 Annex 3
- Swiss-Manager — https://swiss-manager.at/
- Vega / Orion / VegaTeam — https://www.vegachess.com/v/ ; info64/FEDA — https://info64.org/info/sobre-esto/
- UTU Swiss — https://utuswiss.co.uk/ ; Tournament Director — https://tournamentdirector.co.uk
- SwissSys — https://www.chessroster.com/swisssys ; WinTD — https://www.estima.com/chess/
- Swiss-Chess — https://www.swiss-chess.de/
- ChessManager — https://www.chessmanager.com/ (precios: https://www.chessmanager.com/fr-fr/pricing)
- Tornelo — https://tornelo.com/
- Sharly Chess — https://thp.sharly-chess.com/ ; https://github.com/Sharly-Chess/sharly-chess (AGPL-3.0)
- bbpPairings — https://github.com/BieremaBoyzProgramming/bbpPairings (Apache-2.0)
- JaVaFo — http://java-fo.sourceforge.net/
- py4swiss — https://github.com/Moritz72/py4swiss (MIT)
- TieBreakServer/gacrux — https://github.com/OttoMilvang/TieBreakServer (MIT)
- trfparse — https://github.com/Moritz72/trfparse (MIT)
- ChessPairings.org — https://chesspairings.org/es
- Jaquea — https://jaquea.com/
- Comparativa de precios/plataformas (octubre 2026) — https://checkmateirl.com/blog/chess-tournament-software/
