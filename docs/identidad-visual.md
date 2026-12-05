# Identidad visual de ElectroHogar Ventas

Todas las pantallas se arman con lo que dice este archivo. Si una pantalla necesita algo que aquí no está, primero se agrega aquí y después se usa.

La base es Material Design 3 de Google: sus roles de color, su escala de letra y sus componentes (riel de navegación, botones, chips, barra de búsqueda, avisos). Sobre esa base van las decisiones propias de una tienda de seis personas.

## Personalidad: el mostrador de confianza

ElectroHogar Delgado es una tienda familiar de un solo local en San Miguel. Quien usa el sistema tiene al cliente delante, así que cada pantalla responde a una pregunta: ¿dónde miro y qué aprieto?

- **Directo.** Un solo botón relleno por pantalla, el de la acción principal: Cobrar, Imprimir, Registrar, Entrar. Lo demás va tonal, con contorno o como texto.
- **Ordenado.** Cada pantalla tiene un lugar fijo para cada cosa: el menú a la izquierda, el título y su acción arriba, el trabajo en el centro.
- **Ágil.** Búsqueda con teclado, cifras alineadas, botones de 40 px o más.
- **Cercano.** Textos en castellano llano ("No alcanza el stock", no "Error 409").

## Distribución

| Parte | Qué va |
|---|---|
| Riel de navegación (izquierda) | Panel, Vender, Historial, Stock y Ajustes, según los permisos del rol. Abajo, la inicial del usuario y Salir |
| Cabecera | Arriba un rótulo pequeño (la fecha o de qué es la lista), el título de la pantalla, y a la derecha su acción y el nombre de quien atiende |
| Contenido | Uno de los dos esquemas de M3 de abajo |

Los dos esquemas:

- **Lista y detalle** (Historial, Stock). La lista a la izquierda; al elegir una fila, su detalle a la derecha. Si no hay nada elegido, el panel derecho muestra el resumen del día o una indicación.
- **Panel de apoyo** (Vender). Lo que se busca a la izquierda; la venta en curso a la derecha, siempre a la vista, con el total y Cobrar. Debajo, en segundo plano, lo ya cobrado hoy.

El Panel del gerente va de lo general a lo particular: las cifras de hoy en una franja, después la semana y lo que hay que pedir, y al final lo más vendido y las últimas ventas.

Debajo de 1100 px los dos paneles se apilan; debajo de 760 px el riel pasa a ser una barra abajo.

## Colores

Se usan solo las variables de `static/css/base.css`. Ningún color se escribe suelto en una plantilla.

| Variable | Rol en M3 | Uso |
|---|---|---|
| `--papel` | surface | Fondo de la aplicación |
| `--hoja` | surface container lowest | Paneles y tablas |
| `--hoja-tenue`, `--hoja-alta` | surface container | Fila al pasar el mouse, buscador |
| `--renglon` | outline variant | Bordes y separadores |
| `--contorno` | outline | Campos y botones con contorno |
| `--tinta`, `--tinta-suave` | on surface | Texto principal y secundario |
| `--sello` | primary | El botón principal y lo elegido en el riel |
| `--sello-claro` | secondary container | Botón tonal, chip elegido, fila elegida |
| `--aviso`, `--falla` | | Stock en el mínimo, agotado, anulada |

**El color de estado solo marca lo que se sale de lo normal.** Una venta cobrada o un stock suficiente van sin color; agotado, en el mínimo y anulada llevan un punto y el texto en su color.

## Letra

Roboto en todo, con cifras tabulares para que los montos se alineen en columna. Títulos de pantalla 24 px, de panel 16 a 18 px, cuerpo 14 a 16 px. El total de la venta, 32 px.

Las cifras van alineadas a la derecha y con dos decimales: `S/ 2 199.00`.

## Forma

- Espacios en múltiplos de 4 px: 4, 8, 12, 16, 24, 32, 48.
- Paneles planos con borde fino y esquinas de 12 px. La sombra queda para lo que flota (los avisos).
- Botones en píldora; campos con esquina de 4 px.
- Iconos Material Symbols solo donde reemplazan una palabra (el menú, cerrar, quitar, día anterior). Nada de iconos encima de cada título.

## Avisos

Los mensajes salen abajo, como el snackbar de M3. Los de éxito se van solos a los 6 segundos; los de error y el de la venta cobrada, que trae el enlace a la boleta, se quedan hasta cerrarlos.

## Teclado

| Tecla | Qué hace |
|---|---|
| `/` | Lleva el cursor a la búsqueda |
| Escribir en la búsqueda | Filtra la lista al cuarto de segundo, sin recargar la página ni perder el cursor |
| `Enter` en la búsqueda | Agrega a la venta el primer producto encontrado |
| `F9` | Cobra la venta |

Los atajos se muestran al lado de lo que reemplazan.

## Lo que no va

- Todos los botones como principales, o dos botones rellenos en la misma pantalla.
- Tablas una debajo de otra sin decir cuál mirar. Los resúmenes van en el panel lateral.
- Bordes gruesos de color en un solo lado de una caja.
- Tarjetas de cifras con fondo de color, píldoras de colores para estados normales, el semáforo verde, amarillo y rojo.
- Degradados, vidrio esmerilado, sombras grandes, emojis, ilustraciones.
- Textos genéricos: "Aceptar", "Enviar", "Algo salió mal". Cada botón dice lo que hace y cada error dice qué pasó y qué hacer.

## Referencias

- [Material Design 3](https://m3.material.io/): layouts canónicos (lista y detalle, panel de apoyo), riel de navegación, botones, chips, barra de búsqueda y snackbar.
- [Square Point of Sale](https://squareup.com/us/en/release-notes/release-notes-september-10th): la venta en curso siempre visible junto a la lista de productos.
