# Registro de cambios

Los cambios de cada versión se anotan aquí. Las versiones siguen el formato `MAYOR.MENOR.PARCHE`.

## [Sin publicar]

### Cambiado

- Los diagramas de componentes, de inicio de sesión y de anulación muestran el panel, el historial y la escalera de roles.

## [1.0.0] - 2026-12-04

La versión del proyecto final: roles en escalera, historial, panel del gerente, interfaz en Material Design 3, contenedores y despliegue en la nube.

### Cambiado

- Los roles van en escalera: el encargado de inventario también vende y el gerente también vende y registra stock. La cajera puede consultar el stock y el kárdex. El gerente entra a su panel (#69).
- La interfaz sigue Material Design 3: menú en un riel a la izquierda, cabecera con el título y la acción de cada pantalla, Historial y Stock como lista y detalle, la venta en curso siempre a la vista en Vender y un solo botón principal por pantalla. El color queda para agotado, en el mínimo y anulada. Tipografía Roboto, CSS propio (#81).
- Las consultas que se repetían pasan a los modelos (`Producto.objects.buscar()`, `Venta.objects.cobradas()`, etc.) y las cifras del historial y del panel a `ventas/reportes.py` (#82).
- Los iconos son Material Symbols de Google.
- Cada producto muestra su foto o, si no tiene, el icono de su categoría, en la venta y en el inventario.

### Corregido

- El buscador de Vender y de Stock no filtraba hasta presionar Enter; ahora filtra mientras se escribe (#71).
- Sin sesión, Vender, Historial, Stock y Panel salían en blanco; ahora mandan a Entrar (#82).
- En el filtro de cajas del historial aparecía quien solo tenía una venta a medias (#82).
- La fecha del historial salía como mes/día en navegadores en inglés: la página declara `es-PE` y las capturas se sacan en español (#72).
- Faltaban las variables `--tinta` y `--tinta-suave` desde el cambio de paleta; una prueba revisa ahora que toda variable usada esté definida (#64).
- Aviso de WhiteNoise por la carpeta `staticfiles` al trabajar en desarrollo; ahora se activa solo con DEBUG apagado (#55).

### Agregado

- Simulaciones reproducibles (`docs/simulaciones/simular.py`) sobre una base aparte, con captura de cada pantalla, que cubren el flujo final: venta con boleta, agotado y stock insuficiente, el encargado que vende, el panel y la anulación del gerente, y los accesos que se niegan (#78).
- `docker-compose.yml` con la app y PostgreSQL; el CI lo levanta en cada pull request y entra con la cajera (#75).
- Despliegue en Render con la base en Neon: `render.yaml`, `DATABASE_URL` con SSL y HTTPS detrás del proxy de Render (#76).
- Plantillas para reportar errores, proponer tareas y abrir pull requests (#73).
- El CI revisa el estilo del código con `ruff` antes de correr las pruebas (#82).
- Historial de ventas: cada uno ve las suyas por día, con el detalle y la boleta; el gerente ve las de todos y busca por número, cajero o producto (#70).
- La pantalla de venta muestra "Tus ventas de hoy" con la boleta de cada una, así la venta no se pierde al cobrar (#67).
- Panel del gerente (`/panel/`): lo cobrado hoy contra ayer, número de ventas, ticket promedio, ganancia estimada, gráfico de los últimos 7 días, lo más vendido de la semana, productos por pedir y últimas ventas.
- Boleta imprimible por venta (`/ventas/<n>/boleta/`) con la operación gravada y el IGV separados. El cajero la ve al cobrar y el gerente desde las ventas del día. No reemplaza a la boleta electrónica de SUNAT.
- Filtro por categoría en la pantalla de venta y en productos y stock, que se conserva al agregar productos o registrar movimientos.

## [0.2.1] - 2026-11-18

Corrección encontrada después de publicar la 0.2.0, al correr las simulaciones.

### Corregido

- El gerente caía en un bucle de redirecciones al abrir la pantalla de venta (#68).
- Al entrar a una pantalla de otro rol se veía una página en blanco que decía "403 Forbidden"; ahora se explica y se ofrece volver a la pantalla propia (#50).

## [0.2.0] - 2026-11-18

Las pantallas propias de los tres roles, el modelo de datos y la integración y entrega continua.

### Agregado

- Workflow de GitHub Actions que revisa la configuración, las migraciones y corre las pruebas en cada push y pull request hacia `develop` y `main`.
- Roles de gerente, cajero y encargado de inventario como grupos de Django, y el comando `cargar_demo` con usuarios y catálogo de prueba.
- Guía de identidad visual (`docs/identidad-visual.md`) y plantilla base de las pantallas.
- Inicio de sesión que lleva a cada rol a su pantalla.
- Pantalla de venta del cajero: búsqueda, venta en curso como hoja de talonario, control de stock al agregar y cobro con F9.
- Pantalla de productos y stock del encargado: filtro de lo que hay que pedir, kárdex de cada producto con su saldo, ingreso de mercadería y ajuste por conteo. El gerente la ve sin poder registrar.
- Menú de la barra según los permisos de cada rol.
- Ventas del día para el gerente: lo cobrado, el cuadre por caja, el detalle de cada venta y la anulación con motivo, que devuelve los productos al stock.
- Modelo de la base de datos en cuatro niveles (conceptual, clases, lógico y físico) y `esquema.sql` de PostgreSQL, generados desde los modelos con `docs/diseno/datos.py`.
- Diagrama de componentes y diagramas de secuencia de inicio de sesión, venta y cobro, ingreso de mercadería y anulación.
- Entrega continua: al crear un tag `v*` se corren las pruebas, se publica la imagen Docker en GitHub Packages y se crea la release (`entrega.yml`). Dockerfile con Gunicorn y WhiteNoise.

### Corregido

- El gerente caía en un bucle de redirecciones al abrir la pantalla de venta (#68).
- La pantalla de entrada usaba recursos típicos de plantilla (#30).
- La venta guardaba la hora en que se agregó el primer producto en vez de la del cobro, y podía caer en el día anterior en el cuadre (#37).
- El código del producto se partía en dos líneas en la lista completa de Productos y stock (#47).

## [0.1.0] - 2026-10-22

Primera versión: el diseño del sistema y la base del proyecto. Todavía no hay pantallas propias; se usa el panel de administración de Django.

### Agregado

- Estructura inicial del repositorio, con README, `.gitignore` y la carpeta del diseño.
- Modelo del sistema en `docs/diseno/modelo.toml`: tres actores, catorce casos de uso en tres módulos y seis entidades.
- Script que genera el documento del modelo.
- Diagrama general de casos de uso.
- Proceso de venta en tienda en BPMN 2.0, el actual y el que usa el sistema.
- Diagrama de actividades de confirmar el cobro y descontar el stock, con los casos de stock insuficiente y de falla a la mitad.
- Proyecto Django con las apps de inventario y ventas. El stock solo cambia por movimientos registrados, y confirmar una venta descuenta todo o nada.
