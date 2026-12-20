# Guía rápida del árbitro

## La ventana
La aplicación tiene barra de menú (**Archivo**: torneos, nuevo, TRF, cerrar aplicación · **Torneo**: panel,
jugadores, emparejar/resultados, clasificación, byes, QR, editar · **Ver**: modo claro/oscuro, color,
pantalla completa, recargar · **Ayuda**: guía rápida y acerca de), barra de herramientas con los botones
principales y barra de estado abajo (torneo y ronda, enlace local y si el enlace público está activo).
El contenido ocupa todo el ancho de la ventana.

## 1. Crear el torneo
*Administración → + Nuevo torneo*. El asistente pide:
- **Nombre** y **tipo**: *Suizo* (emparejamiento FIDE holandés) o *Liga* (todos contra todos).
- **Fechas**, lugar, ciudad, **ritmo** (Clásico / Rápido / Blitz / Bala) y **detalle** del ritmo (90+30, 10+5…).
  Del ritmo elegido depende el **Elo que se usa** para ordenar a los jugadores y para los desempates de Elo
  (clásico → Elo clásico; rápido → Elo rápido; blitz/bala → Elo blitz; si no tiene ese Elo se usa el clásico).
- **Rondas** (en liga se calculan solas: n−1, o n si son impares; marca *doble vuelta* para ida y vuelta).
- **Color del nº 1** en la ronda 1: se elige en la lista (Blancas / Negras).
- **Desempates**: cinco cajas en orden (1.º, 2.º, 3.º, 4.º, 5.º). El 1.º se aplica primero; si sigue el empate, el 2.º, etc.
  Recomendado suizo de club: 1.º Buchholz Cut-1, 2.º Buchholz, 3.º Sonneborn-Berger, 4.º Encuentro directo, 5.º Victorias con negras.
  En liga no se usa Buchholz: elige Encuentro directo, Sonneborn-Berger, Victorias…
- Opcional: horario de cada ronda (una línea por ronda; sale en la página pública).

## 2. Inscribir jugadores
En *Jugadores*:
- Escribe en el buscador **apellidos y nombre** (como en la FIDE: «VALLEJO PONS» o «GARCIA, Ana»). Salen los candidatos con federación, Elo y año; elige uno y se rellenan todos los datos. Después pon el **club** (y marca *Jugadora* si procede) y pulsa **Añadir jugador**.
- Sin Internet, rellena los campos a mano.
- La app calcula la categoría (sub-8…sub-18, veteranos +50/+65, femenino, tramos de Elo) por el año de nacimiento y el Elo.
- En la tabla: **Presente/No presentado** (los no presentados no se emparejan), **Retirar/Reincorporar** (el retirado deja de emparejarse; sus rondas cuentan como bye de 0), **Pagado**, **Borrar** (solo antes de empezar) y **Bye r.N** (½ punto o 0 puntos para la próxima ronda).
- Antes de la ronda 1 los dorsales (TPN) se ordenan solos por Elo, título y nombre.

## 2 bis. Byes, ausencias y retiradas (página «Byes y retiradas»)
En el torneo → **Byes y retiradas** hay una tabla con todos los jugadores y todas las rondas:
- En las rondas **aún no emparejadas** eliges por jugador: **Juega**, **Bye ½ punto**, **Bye 0 puntos** (no juega) o **Bye 1 punto** concedido.
  Al emparejar esa ronda, el jugador no se empareja y suma esos puntos (aparece como fila de bye en la ronda).
- **Retirada**: eliges «Retirado desde ronda N». Desde esa ronda no se vuelve a emparejar y sus rondas posteriores cuentan 0 puntos.
  Se puede anular (volver a «Activo») mientras no se haya emparejado esa ronda.
- En las rondas **ya emparejadas** la tabla solo muestra lo que pasó (½, 0, 1, PAB, descansa o el resultado); para cambiarlo hay que deshacer la ronda.
- **No presentado**: el botón *Presente/No presentado* de la lista de jugadores hace que, al emparejar, reciba un **bye de 0 puntos** en lugar de jugar.
- En **Liga**, si un jugador se retira, sus partidas pendientes quedan como incomparecencia (0-1F / 1-0F) y el rival suma la victoria.
- En la lista de jugadores se ven las etiquetas «Retirado desde r.N» y «Byes: r2 ½, r4 0».

## 2 ter. Enlace permanente, importar jugadores y copia de seguridad
- **Enlace permanente (GitHub Pages)** en QR / Publicar: una copia estática del torneo con dirección fija
  `https://usuario.github.io/repositorio/<token>/`. Se configura una vez (repositorio público + token de GitHub
  con permiso repo) y desde el primer día se puede compartir; los inscritos aparecen según se apuntan.
  Con «publicar automáticamente» se actualiza al guardar jugadores, emparejar, guardar resultados y cerrar rondas.
  Funciona con el portátil apagado (muestra la última copia). El enlace temporal de Cloudflare sigue disponible.
- **Importar / exportar jugadores (CSV)** en la página de Jugadores: exporta con `;` (Excel) y vuelve a importar
  en otro torneo; también se puede pegar desde Excel. Columnas: nombre; fide_id; titulo; fed; elo; elo_rapido;
  elo_blitz; anio_nacimiento; femenino; club; pagado; presente; byes; retirado_desde.
- **Copia de seguridad** en Torneos: descarga `ebano-backup-AAAAMMDD-HHMM.json` con torneos, jugadores y
  emparejamientos; «Restaurar copia» sustituye todo lo que haya por el contenido del archivo.
- Las **titulaciones** (GM, IM, WFM…) salen como tarjetita dorada junto al nombre en todas las tablas
  (admin y páginas públicas).

## 2 quater. Banderas, categorías automáticas y propias
- En jugadores (admin y público) cada jugador lleva la **bandera** de su federación (ESP, FRA…) y la **federación**.
- Las **categorías automáticas** (Sub-8…Sub-18, Absoluto, Veterano +50/+65, Femenino, Sin Elo) salen como
  etiquetas junto al nombre.
- En **Torneo → Categorías** se definen **categorías propias** (una por línea: `Etiqueta | tipo | valor`;
  tipos `edad_min`, `edad_max`, `femenino`, `elo_min`, `elo_max`); aparecen como etiquetas en jugadores y
  como filtros en la clasificación (admin y pública).
- El buscador FIDE muestra **primero los jugadores de España** y después el resto.

## 2 quinquies. Clasificaciones por categoría (activables) y orden de las etiquetas
- En **Torneo → Categorías** hay casillas para elegir qué **clasificaciones por categoría** tendrá el torneo
  (Sub-8…Sub-18, Veteranos +50/+65, Femenino, tramos de Elo). Por defecto: Sub-8 a Sub-18, veteranos y femenino.
  Se puede hacer antes de inscribir jugadores.
- Son **acumulativas**: un sub-12 cuenta también en sub-14, sub-16 y sub-18. La página pública (portada) muestra
  el podio de cada categoría activada con enlace a su clasificación completa (`?cat=sub-16`); el desplegable de
  clasificación (admin y pública) solo ofrece las categorías activadas más las propias.
- Junto al nombre, el orden es: **tarjeta de titulación**, **bandera** (FIDE 🏳️ si no tiene federación) y **nombre**.
  Título, federación, club y el resto se cambian en «Editar ficha» de cada jugador.

## 2 sexies. Lista por Elo y PDF para imprimir
- La lista de jugadores (admin y pública) se ordena **por Elo** de mayor a menor (el del ritmo del torneo),
  con el dorsal (Nº) a la izquierda.
- Botón **PDF para imprimir** (en el panel del torneo y en QR / Publicar): genera un A4 en un solo archivo con
  - portada: nombre del torneo en grande, **QR enorme** (enlace permanente si está configurado; si no, el público
    o el local) y el nombre otra vez debajo;
  - **jugadores inscritos** (por Elo, con título, dorsal, Elo y club);
  - **clasificación** con los desempates (si ya hay rondas);
  - una página por ronda con las mesas (blancas, negras, resultado) y los byes/descansos.

## 2 septies. Eliminar jugador
En la lista de jugadores cada fila tiene el botón rojo **Eliminar** (con confirmación), útil para duplicados o
errores de inscripción. Antes de empezar el torneo borra y renumera los dorsales. Con rondas ya emparejadas,
un jugador que **ya tiene partidas o byes** no se borra (para eso está **Retirar**); un inscrito tardío que aún
no ha jugado sí se puede eliminar, y los dorsales se compactan sin huecos para el TRF.

## 2 octies. Bandera FIDE, descripción pública y enlace de inscripción
- Sin federación (o FID) se muestra la **bandera oficial de la FIDE** (imagen SVG descargada de ratings.fide.com,
  `static/bandera-fide.svg`), no un emoji; se incluye en la copia estática de GitHub Pages.
- En **Editar torneo**: **Descripción pública** (texto libre; sale en la portada pública) y **Enlace de inscripción**
  (formulario, web del club…; se añade https:// si falta y aparece en la portada pública, en la lista de inscritos
  y en el panel del torneo).

## 2 nonies. Elo y año de nacimiento
Si al importar un fichero (o pegar filas) un **año de nacimiento** acaba en un campo de Elo (columnas cambiadas:
Elo 0, rápido 0 y blitz con un año), la app lo detecta, lo devuelve a «Año de nacimiento» y deja ese Elo en 0.
Sin Elo se muestra «—» (sin puntos), nunca «0». Un Elo real de cuatro cifras no se toca si ya hay año.

## 2 decies. Tema en la copia de GitHub Pages y columna Año
- La copia estática de GitHub Pages lleva su propio script de tema: **modo claro/oscuro** (☀️/🌙) y los cuatro
  colores (Verde, Azul, Vino, Grafito) funcionan también en el enlace permanente y se recuerdan en el navegador.
- Las listas de jugadores (admin y pública) y el PDF llevan una columna **Año** (año de nacimiento; «—» si falta),
  y la lupa también encuentra por año.

## 2 undecies. Columnas configurables, orden y categorías específicas
- En las listas de jugadores (administración y pública) hay **⚙ Columnas** para elegir qué columnas ver
  (por defecto: Jugador, Elo, Año, Club, Categoría; opcionales: Nº, Federación, ID FIDE, Estado…).
  La elección se recuerda en el navegador. Se **ordena pulsando una cabecera** (Elo, Año, Club, Categoría, Nombre…),
  con un segundo clic para invertir. También funciona en la copia de GitHub Pages, igual que la lupa y el tema.
- «Absoluto» ya no se muestra: solo salen las categorías específicas (Sub-8…Sub-18, Veterano +50/+65, Femenino,
  categorías propias) y tampoco aparece en el desplegable de clasificación (queda «Todos los jugadores»).

## 2 duodecies. Editar con doble clic y lupa en todas las tablas
- En la lista de jugadores (administración) se edita la ficha haciendo **doble clic en el nombre**: se abre un
  diálogo con todos los campos (también se cierra con Esc, con ✕, con Cancelar o pulsando fuera). Ya no hay
  desplegable «Editar ficha» en cada fila. Los botones Presente / Retirar / Pagado / Eliminar siguen ahí.
- La **lupa 🔍 Buscar jugador** está también en: emparejamientos de cada ronda (admin y pública), próxima ronda,
  clasificación (admin y pública), cuadro cruzado e incidencias (busca por cualquiera de los dos jugadores de la mesa).
  En la copia de GitHub Pages la lupa, las columnas, el orden y el tema funcionan igual (si un cambio tarda en
  verse, recarga con Ctrl+F5: GitHub Pages cachea el HTML unos minutos).

## 2 terdecies. Incomparecencias, publicación al instante y categoría Absoluto
- Una **incomparecencia** se muestra como **+ −** o **− +** (el «+» se lleva el punto, el «−» es el que no
  comparece; ya no se pone «(incomp.)»): en la ronda, en el historial del jugador, en el cuadro y en el PDF. Al guardar los resultados,
  si alguien perdió por incomparecencia, el panel del torneo muestra **«No comparecieron en la ronda N»** con un
  botón **Retirar del torneo** (o dejarlo y sigue emparejándose) antes de emparejar la siguiente ronda.
- **Publicación automática activada por defecto** en cuanto hay repositorio y token de GitHub: al guardar
  resultados, emparejar, tocar jugadores/byes o editar el torneo se sube solo a GitHub Pages (se puede desmarcar
  en QR / Publicar). En la copia pública, en vez del cartel grande, sale junto a «ÉbanoTournament»
  **«Actualizado a DD/MM HH:MM»** en pequeño, y la página se refresca cada 30 s.
- En la **Categoría**: el que no tenga ninguna categoría específica (ni sub-X, ni veterano, ni femenino ni propia)
  sale como **Absoluto**; los demás solo con su(s) categoría(s). «Sin Elo» ya no se mezcla en la categoría
  (el Elo vacío se sigue viendo como «—»).

## 2 quaterdecies. Puntos antes de la ronda en los emparejamientos
En los emparejamientos (ronda de administración, ronda pública y próxima ronda) cada jugador lleva una
etiqueta con los **puntos que tenía antes de esa ronda** (p. ej. `1.0`), con el resultado en medio. En el PDF,
la tabla de cada ronda lleva columnas **Pts** junto a Blancas y Negras. En la ronda 1 todos salen con 0.0.

## 2 quindecies. Teclas rápidas para pasar resultados y revisión de ausentes
- En la pantalla de la ronda (administración) hay un desplegable **⌨ Teclas rápidas** con los atajos:
  `1` → 1-0 (ganan blancas) · `2` → 0-1 (ganan negras) · `3` → ½-½ (tablas) · `4` → + − (incomparecencia negras)
  · `5` → − + (incomparecencia blancas) · `6` → − − (doble incomparecencia). Al pulsar la tecla se rellena el
  desplegable de esa mesa y el cursor **salta solo a la siguiente mesa**; al acabar, Guardar resultados. El cursor
  se coloca en la primera mesa sin resultado y las opciones del desplegable llevan su número de tecla delante.
- Al guardar los resultados de una ronda completa, si alguien no compareció la app **salta a la página «No
  comparecieron en la ronda N»** con tres opciones por jugador: **Sigue** (se le empareja), **Se retira del torneo**
  (no se le empareja más, sus rondas pendientes cuentan 0) o **Bye 0 en la ronda N+1** (descansa esa ronda sin
  puntos y sigue después). Se aplica todo junto y vuelve al panel.

## 2 sedecies. Ficha del jugador en la ronda, categorías de Elo y podios superiores
- En los emparejamientos de cada ronda (administración) **pulsa en el nombre de un jugador**: se abre su ficha
  con sus partidas ronda a ronda (color, rival, puntos antes, resultado) y un desplegable para **cambiar
  cualquier resultado** (se guarda solo y republica). El desplegable de resultados ya no lleva números de tecla
  delante (`1-0`, `½-½`, `0-1`, `+ −`, `− +`, `− −`); las teclas 1-6 siguen funcionando y saltan a la siguiente mesa.
- En **Torneo → Categorías** se pueden activar las de **Elo** (sub-2000, sub-1800, sub-1600, sin Elo, 2000+, 2200+):
  por defecto quedan activadas sub-2000, sub-1800, sub-1600 y sin Elo; no salen como etiqueta en la ficha, solo
  como clasificación. Las de Elo van **por encima** de las de sub-edad en la lista y en los desplegables.
- Casilla **«Acceder a podios de categorías superiores»** (marcada por defecto): un sub-12 entra también en los
  podios sub-14/16/18 y un 1600 en sub-1800 y sub-2000. Si se desmarca, cada jugador sale solo en su categoría.

## 2 septendecies. Portada pública: lista de jugadores y categorías en Clasificación
- En la **portada pública** (y en la copia permanente de GitHub Pages) se ha quitado el bloque de
  «Clasificación por categorías» y en su lugar va una tarjeta **«Jugadores inscritos»** con los 10 primeros
  por Elo (título, bandera, nombre, Elo, club y categoría) y el enlace a la **lista completa**.
- La **clasificación por categorías** (podios de cada categoría activada) está ahora al final de la página
  **Clasificación**, cuando se ve la general; con «Ver completa» se abre la de esa categoría.

## 2 duodevicies. Desplegable de clasificación en la copia permanente
- En la copia estática de GitHub Pages el desplegable **«Clasificación de:»** ya funciona: al elegir una
  categoría navega a su página (`clasificacion-sub-16.html`, `clasificacion-sub-2000.html`…), y
  «Todos los jugadores» vuelve a la general. (Antes el desplegable solo funcionaba en la versión en vivo.)

## 3. Emparejar y pasar resultados
- *Emparejar ronda N* (botón dorado). El suizo usa bbpPairings (holandés FIDE 2026); la liga genera su calendario Berger con colores equilibrados.
- En la ronda: introducir resultados (1-0, 0-1, ½-½, 1-0/0-1 por incomparecencia) y **Guardar resultados**.
- No se puede emparejar la ronda siguiente hasta cerrar la anterior.
- *Deshacer ronda* solo si aún no tiene resultados.
- Los colores de cada jugador (N = blancas, B = negras, P = descanso, D = bye) se ven en la clasificación.

## 4. Clasificación y desempates
- *Clasificación* muestra posición, puntos, desempates, colores y filtro por categoría. El filtro **solo muestra** esa categoría; los desempates siguen calculándose con todos los rivales.
- Las pestañas *Tras ronda 1, 2…* muestran la clasificación de cada momento.
- Se aplican las reglas de byes e incomparecencias de FIDE C.07 §16.

## 5. Publicar con QR y enlace
En *QR y enlace*:
- **QR local**: los móviles conectados a la misma Wi-Fi (o al hotspot del portátil) entran a la portada. Funciona sin Internet.
- **QR público**: pulsa *Abrir enlace público*; se descarga `cloudflared` la primera vez y obtienes una dirección `https://….trycloudflare.com` para compartir con cualquiera. Se cierra al apagar la app.
- Hay QR por página: portada, clasificación, próxima ronda, ronda actual y jugadores.
- La portada enlaza con todo: clasificación general, por categorías, próxima ronda, rondas pasadas, inscritos, ficha de cada jugador y cuadro cruzado.

## Después del torneo
- *Descargar TRF* para el informe FIDE/FEDA.
- Los datos quedan en `~/.local/share/EbanoTournament/ebano.db` (Linux) o `%LOCALAPPDATA%\EbanoTournament\ebano.db` (Windows): copia ese archivo como respaldo.

## Notas
- Si el móvil no carga la página local: comprueba que está en la misma Wi-Fi y que el cortafuegos del portátil permite el puerto 8080 (en Windows sale un aviso la primera vez: permitir en redes privadas).
- El reparto de premios, la inscripción online con pago y los equipos están en la fase 2 (ver PENDIENTE.md).
