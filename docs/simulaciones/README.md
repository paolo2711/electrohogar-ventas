# Simulaciones

Escenarios con los que se prueba el sistema como lo usaría cada puesto de la tienda. `simular.py` crea una base SQLite aparte con los datos de `cargar_demo`, recorre los escenarios y guarda cada pantalla; con Microsoft Edge las convierte en PNG.

```
python docs/simulaciones/simular.py [carpeta_de_las_capturas]
```

| N.º | Escenario | Usuario |
|---|---|---|
| E1 | Inicio de sesión correcto e incorrecto | mquispe |
| E2 | Registro de un producto nuevo en Administración | jflores |
| E3 | Ingreso de mercadería y kárdex | jflores |
| E4 | Ajuste por conteo, y el rechazo cuando falta el motivo | jflores |
| E5 | Venta, cobro, boleta y la venta en el historial de la cajera | mquispe |
| E6 | Producto agotado y stock insuficiente | mquispe |
| E7 | El encargado también vende | jflores |
| E8 | Panel, historial de toda la tienda, búsqueda y anulación | rdelgado |
| E9 | Control de acceso: lo que la cajera consulta, lo que no, y sin sesión | mquispe |
