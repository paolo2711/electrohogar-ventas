from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from inventario.models import Categoria, MovimientoStock, Producto
from inventario.servicios import StockInsuficiente, registrar_movimiento

from .models import DetalleVenta, Venta
from .reportes import cambio_porcentual, semana_hasta
from .servicios import VentaNoValida, anular_venta, confirmar_venta


class ConfirmarYAnular(TestCase):
    def setUp(self):
        usuarios = get_user_model().objects
        self.cajero = usuarios.create_user('caja1', password='x')
        self.gerente = usuarios.create_user('gerente', password='x')
        cat = Categoria.objects.create(nombre='Refrigeradoras')
        self.refri = Producto.objects.create(
            codigo='REF-001', nombre='Refrigeradora', marca='LG', modelo='GT32',
            categoria=cat, precio_venta=Decimal('2199.00'), costo=Decimal('1700.00'), stock_minimo=1,
        )
        self.micro = Producto.objects.create(
            codigo='MIC-001', nombre='Microondas', marca='Samsung', modelo='MS23',
            categoria=cat, precio_venta=Decimal('399.00'), costo=Decimal('280.00'),
        )
        registrar_movimiento(self.refri, MovimientoStock.INGRESO, 2, self.gerente)
        registrar_movimiento(self.micro, MovimientoStock.INGRESO, 5, self.gerente)

    def venta(self, *items):
        v = Venta.objects.create(cajero=self.cajero)
        for producto, cantidad in items:
            DetalleVenta.objects.create(venta=v, producto=producto, cantidad=cantidad,
                                        precio_unitario=producto.precio_venta)
        return v

    def stock(self, producto):
        producto.refresh_from_db()
        return producto.stock_actual

    def test_confirmar_descuenta_el_stock_y_calcula_el_total(self):
        v = confirmar_venta(self.venta((self.refri, 1), (self.micro, 2)), self.cajero)
        self.assertEqual(v.estado, Venta.CONFIRMADA)
        self.assertEqual(v.total, Decimal('2997.00'))
        self.assertEqual(self.stock(self.refri), 1)
        self.assertEqual(self.stock(self.micro), 3)

    def test_si_un_producto_no_alcanza_no_se_descuenta_nada(self):
        # El microondas alcanza, pero la refrigeradora no: no debe quedar ningún descuento.
        v = self.venta((self.micro, 2), (self.refri, 3))
        with self.assertRaises(StockInsuficiente):
            confirmar_venta(v, self.cajero)
        v.refresh_from_db()
        self.assertEqual(v.estado, Venta.REGISTRADA)
        self.assertEqual(self.stock(self.micro), 5)
        self.assertEqual(self.stock(self.refri), 2)

    def test_no_se_confirma_dos_veces(self):
        v = confirmar_venta(self.venta((self.micro, 1)), self.cajero)
        with self.assertRaises(VentaNoValida):
            confirmar_venta(v, self.cajero)
        self.assertEqual(self.stock(self.micro), 4)

    def test_la_venta_queda_con_la_hora_del_cobro(self):
        from datetime import timedelta

        from django.utils import timezone
        v = self.venta((self.micro, 1))
        Venta.objects.filter(pk=v.pk).update(fecha=timezone.now() - timedelta(hours=3))
        confirmar_venta(v, self.cajero)
        v.refresh_from_db()
        self.assertLess(timezone.now() - v.fecha, timedelta(minutes=1))

    def test_anular_devuelve_el_stock(self):
        v = confirmar_venta(self.venta((self.refri, 2)), self.cajero)
        anular_venta(v, self.gerente, 'El cliente se arrepintió')
        v.refresh_from_db()
        self.assertEqual(v.estado, Venta.ANULADA)
        self.assertEqual(v.anulada_por, self.gerente)
        self.assertEqual(self.stock(self.refri), 2)

    def test_anular_pide_motivo(self):
        v = confirmar_venta(self.venta((self.micro, 1)), self.cajero)
        with self.assertRaises(VentaNoValida):
            anular_venta(v, self.gerente, '')

    def test_no_se_anula_dos_veces(self):
        v = confirmar_venta(self.venta((self.micro, 1)), self.cajero)
        anular_venta(v, self.gerente, 'El cliente se arrepintió')
        with self.assertRaises(VentaNoValida):
            anular_venta(v, self.gerente, 'Otra vez')
        # Las unidades volvieron una sola vez: 5 al inicio, 4 tras la venta, 5 tras anular.
        self.assertEqual(self.stock(self.micro), 5)

    def test_no_se_confirma_una_venta_sin_productos(self):
        v = Venta.objects.create(cajero=self.cajero)
        with self.assertRaises(VentaNoValida):
            confirmar_venta(v, self.cajero)
        v.refresh_from_db()
        self.assertEqual(v.estado, Venta.REGISTRADA)


class PantallaDeVenta(TestCase):
    """La pantalla del cajero: agregar, quitar y cobrar desde el navegador."""

    @classmethod
    def setUpTestData(cls):
        from io import StringIO

        from django.core.management import call_command
        call_command('cargar_demo', stdout=StringIO())

    def setUp(self):
        self.client.login(username='mquispe', password='electrohogar2026')
        self.refri = Producto.objects.get(codigo='REF-003')     # le queda 1 unidad
        self.licuadora = Producto.objects.get(codigo='PEQ-001')  # le quedan 12

    def agregar(self, producto):
        return self.client.post(reverse('ventas:agregar', args=[producto.pk]), follow=True)

    def stock(self, producto):
        producto.refresh_from_db()
        return producto.stock_actual

    def test_el_cajero_entra_directo_a_la_venta(self):
        r = self.client.get(reverse('inicio'), follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse('ventas:venta'))

    def test_el_encargado_y_el_gerente_tambien_venden(self):
        for usuario in ('jflores', 'rdelgado'):
            self.client.login(username=usuario, password='electrohogar2026')
            # el gerente no puede caer en un bucle entre la venta y el login (#68)
            self.assertEqual(self.client.get(reverse('ventas:venta')).status_code, 200, usuario)
            self.agregar(self.refri)
            self.assertEqual(self.client.post(reverse('ventas:cobrar')).status_code, 302)

    def test_sin_permiso_de_venta_ve_la_pagina_de_la_tienda(self):
        get_user_model().objects.create_user('sinrol', password='x')
        self.client.login(username='sinrol', password='x')
        r = self.client.get(reverse('ventas:venta'))
        # La página propia con el camino de vuelta, no un 403 en blanco (#50) ni un bucle (#68).
        self.assertContains(r, 'no es para tu usuario', status_code=403)
        self.assertContains(r, 'Ir a mi pantalla', status_code=403)

    def test_no_deja_agregar_mas_de_lo_que_hay(self):
        self.agregar(self.refri)
        r = self.agregar(self.refri)
        self.assertContains(r, 'No alcanza el stock')
        self.assertEqual(DetalleVenta.objects.get(producto=self.refri).cantidad, 1)

    def test_quitar_resta_de_a_uno_y_luego_saca_el_producto(self):
        self.agregar(self.licuadora)
        self.agregar(self.licuadora)
        detalle = DetalleVenta.objects.get(producto=self.licuadora)
        self.client.post(reverse('ventas:quitar', args=[detalle.pk]))
        detalle.refresh_from_db()
        self.assertEqual(detalle.cantidad, 1)
        self.client.post(reverse('ventas:quitar', args=[detalle.pk]))
        self.assertFalse(DetalleVenta.objects.filter(pk=detalle.pk).exists())

    def test_cobrar_confirma_la_venta_y_descuenta_el_stock(self):
        self.agregar(self.licuadora)
        self.agregar(self.licuadora)
        r = self.client.post(reverse('ventas:cobrar'), follow=True)
        self.assertContains(r, 'cobrada por S/')
        venta = Venta.objects.get()
        self.assertEqual(venta.estado, Venta.CONFIRMADA)
        self.assertEqual(venta.total, Decimal('378.00'))
        self.assertEqual(self.stock(self.licuadora), 10)
        # La siguiente venta empieza de cero.
        self.assertContains(self.client.get(reverse('ventas:venta')), 'Venta nueva')

    def test_la_venta_cobrada_queda_en_tus_ventas_de_hoy(self):
        self.agregar(self.licuadora)
        self.client.post(reverse('ventas:cobrar'))
        venta = Venta.objects.get()
        # Aunque se recargue la pantalla, la venta sigue a la vista con su boleta (#67).
        r = self.client.get(reverse('ventas:venta'))
        self.assertEqual(list(r.context['de_hoy']), [venta])
        self.assertContains(r, reverse('ventas:boleta', args=[venta.pk]))
        self.assertContains(r, 'Ver todo el historial')

    def test_si_otra_caja_se_llevo_la_ultima_unidad_no_se_cobra(self):
        self.agregar(self.refri)
        otra_caja = get_user_model().objects.get(username='rdelgado')
        registrar_movimiento(self.refri, MovimientoStock.VENTA, -1, otra_caja)
        r = self.client.post(reverse('ventas:cobrar'), follow=True)
        self.assertContains(r, 'No se cobró')
        self.assertEqual(Venta.objects.get().estado, Venta.REGISTRADA)


class VentasDelDia(TestCase):
    """Lo que ve el gerente: el día, el cuadre por caja y la anulación."""

    @classmethod
    def setUpTestData(cls):
        from io import StringIO

        from django.core.management import call_command
        call_command('cargar_demo', stdout=StringIO())

    def setUp(self):
        usuarios = get_user_model().objects
        self.cajera = usuarios.get(username='mquispe')
        self.licuadora = Producto.objects.get(codigo='PEQ-001')  # S/ 189, quedan 12
        self.v1 = self.cobrada(2)
        self.v2 = self.cobrada(1)
        self.client.login(username='rdelgado', password='electrohogar2026')

    def cobrada(self, cantidad, cajero=None):
        cajero = cajero or self.cajera
        v = Venta.objects.create(cajero=cajero)
        DetalleVenta.objects.create(venta=v, producto=self.licuadora, cantidad=cantidad,
                                    precio_unitario=self.licuadora.precio_venta)
        return confirmar_venta(v, cajero)

    def test_muestra_lo_cobrado_hoy_y_el_cuadre_por_caja(self):
        Venta.objects.create(cajero=self.cajera)  # en curso, no cuenta
        r = self.client.get(reverse('ventas:del_dia'))
        self.assertEqual(r.context['cuantas'], 2)
        self.assertEqual(r.context['cobrado'], Decimal('567.00'))
        self.assertEqual(list(r.context['por_caja'])[0]['n'], 2)
        self.assertEqual(len(r.context['ventas']), 2)

    def test_en_el_filtro_de_cajas_solo_salen_las_que_cobraron(self):
        encargado = get_user_model().objects.get(username='jflores')
        Venta.objects.create(cajero=encargado)  # solo tiene una venta a medias
        r = self.client.get(reverse('ventas:del_dia'))
        self.assertEqual(list(r.context['cajeros']), [self.cajera])

    def test_otro_dia_sale_vacio(self):
        r = self.client.get(reverse('ventas:del_dia'), {'dia': '2026-01-05'})
        self.assertEqual(r.context['cuantas'], 0)
        self.assertContains(r, 'No hubo ventas')

    def test_el_reporte_suma_las_unidades_por_producto(self):
        r = self.client.get(reverse('ventas:del_dia'))
        filas = list(r.context['por_producto'])
        self.assertEqual(len(filas), 1)
        self.assertEqual(filas[0]['producto__nombre'], 'Licuadora 1,5 L')
        self.assertEqual(filas[0]['unidades'], 3)
        self.assertEqual(filas[0]['importe'], Decimal('567.00'))
        self.assertContains(r, 'Por producto')

    def test_las_ventas_anuladas_no_cuentan_en_el_reporte_por_producto(self):
        gerente = get_user_model().objects.get(username='rdelgado')
        anular_venta(self.v2, gerente, 'Se cobró dos veces')
        r = self.client.get(reverse('ventas:del_dia'))
        filas = list(r.context['por_producto'])
        self.assertEqual(filas[0]['unidades'], 2)
        self.assertEqual(filas[0]['importe'], Decimal('378.00'))

    def test_una_fecha_invalida_muestra_el_dia_de_hoy(self):
        r = self.client.get(reverse('ventas:del_dia'), {'dia': 'no-es-una-fecha'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['dia'], timezone.localdate())
        self.assertEqual(r.context['cuantas'], 2)

    def test_anular_devuelve_el_stock_y_sale_del_total(self):
        r = self.client.post(reverse('ventas:anular', args=[self.v1.pk]), {'motivo': 'Se cobró dos veces'}, follow=True)
        self.assertContains(r, 'anulada')
        self.licuadora.refresh_from_db()
        self.assertEqual(self.licuadora.stock_actual, 11)
        self.assertEqual(r.context['cobrado'], Decimal('189.00'))
        self.assertEqual(r.context['anuladas']['n'], 1)

    def test_sin_motivo_no_se_anula(self):
        r = self.client.post(reverse('ventas:anular', args=[self.v1.pk]), {'motivo': ' '}, follow=True)
        self.assertContains(r, 'No se anuló')
        self.v1.refresh_from_db()
        self.assertEqual(self.v1.estado, Venta.CONFIRMADA)

    def test_la_cajera_ve_solo_sus_ventas_y_no_anula(self):
        de_otro = self.cobrada(1, cajero=get_user_model().objects.get(username='jflores'))
        self.client.login(username='mquispe', password='electrohogar2026')
        r = self.client.get(reverse('ventas:del_dia'))
        self.assertEqual({v.pk for v in r.context['ventas']}, {self.v1.pk, self.v2.pk})
        self.assertNotContains(r, 'Cuadre por caja')
        r = self.client.get(reverse('ventas:del_dia'), {'v': self.v1.pk})
        self.assertNotContains(r, 'Anular venta')
        self.assertContains(r, 'Ver e imprimir boleta')
        self.assertEqual(self.client.get(reverse('ventas:del_dia'), {'v': de_otro.pk}).context['elegida'], None)
        r = self.client.post(reverse('ventas:anular', args=[self.v1.pk]), {'motivo': 'x'})
        self.assertEqual(r.status_code, 403)

    def test_buscar_por_numero_abre_el_dia_de_esa_venta(self):
        r = self.client.get(reverse('ventas:del_dia'), {'n': f'{self.v2.pk:04d}'})
        dia = timezone.localtime(self.v2.fecha).date().isoformat()
        self.assertRedirects(r, reverse('ventas:del_dia') + f'?dia={dia}&v={self.v2.pk}')
        r = self.client.get(reverse('ventas:del_dia'), {'n': '9999'}, follow=True)
        self.assertContains(r, 'No hay una venta N.º 9999')

    def test_el_gerente_filtra_por_cajero_y_por_producto(self):
        encargado = get_user_model().objects.get(username='jflores')
        de_otro = self.cobrada(1, cajero=encargado)
        r = self.client.get(reverse('ventas:del_dia'), {'cajero': encargado.pk})
        self.assertEqual([v.pk for v in r.context['ventas']], [de_otro.pk])
        self.assertEqual(len(r.context['ventas']), 1)
        r = self.client.get(reverse('ventas:del_dia'), {'producto': 'licuadora'})
        self.assertEqual(len(r.context['ventas']), 3)
        r = self.client.get(reverse('ventas:del_dia'), {'producto': 'refrigeradora'})
        self.assertContains(r, 'Ninguna venta de este día coincide')


class PanelDelGerente(TestCase):
    """El panel con el resumen de hoy, la semana y lo que falta pedir."""

    @classmethod
    def setUpTestData(cls):
        from io import StringIO

        from django.core.management import call_command
        call_command('cargar_demo', stdout=StringIO())

    def setUp(self):
        self.cajera = get_user_model().objects.get(username='mquispe')
        self.licuadora = Producto.objects.get(codigo='PEQ-001')  # S/ 189, costo S/ 120

    def cobrada(self, cantidad):
        v = Venta.objects.create(cajero=self.cajera)
        DetalleVenta.objects.create(venta=v, producto=self.licuadora, cantidad=cantidad,
                                    precio_unitario=self.licuadora.precio_venta)
        return confirmar_venta(v, self.cajera)

    def test_resume_lo_cobrado_hoy_y_la_ganancia(self):
        self.cobrada(2)
        self.cobrada(1)
        self.client.login(username='rdelgado', password='electrohogar2026')
        r = self.client.get(reverse('ventas:panel'))
        self.assertEqual(r.context['cobrado'], Decimal('567.00'))
        self.assertEqual(r.context['cuantas'], 2)
        self.assertEqual(r.context['ticket'], Decimal('283.50'))
        self.assertEqual(r.context['ganancia'], Decimal('207.00'))  # 3 × (189 − 120)
        self.assertIsNone(r.context['cambio'])  # ayer no hubo ventas
        self.assertEqual(len(r.context['semana']), 7)
        self.assertEqual(r.context['semana'][-1]['total'], Decimal('567.00'))

    def test_lo_anulado_no_cuenta(self):
        v = self.cobrada(1)
        anular_venta(v, get_user_model().objects.get(username='rdelgado'), 'Error')
        self.client.login(username='rdelgado', password='electrohogar2026')
        r = self.client.get(reverse('ventas:panel'))
        self.assertEqual(r.context['cobrado'], 0)
        self.assertEqual(r.context['anuladas'], 1)

    def test_avisa_los_productos_en_el_minimo(self):
        self.client.login(username='rdelgado', password='electrohogar2026')
        r = self.client.get(reverse('ventas:panel'))
        codigos = {p.codigo for p in r.context['por_pedir']}
        self.assertIn('COC-002', codigos)  # agotada
        self.assertIn('REF-003', codigos)  # le queda 1 y el mínimo es 2

    def test_solo_el_gerente_lo_ve(self):
        self.client.login(username='mquispe', password='electrohogar2026')
        self.assertEqual(self.client.get(reverse('ventas:panel')).status_code, 403)


class BoletaDeVenta(TestCase):
    """La boleta imprimible: la ve su cajera y el gerente, nadie más."""

    @classmethod
    def setUpTestData(cls):
        from io import StringIO

        from django.core.management import call_command
        call_command('cargar_demo', stdout=StringIO())

    def setUp(self):
        usuarios = get_user_model().objects
        self.cajera = usuarios.get(username='mquispe')
        licuadora = Producto.objects.get(codigo='PEQ-001')
        v = Venta.objects.create(cajero=self.cajera)
        DetalleVenta.objects.create(venta=v, producto=licuadora, cantidad=2, precio_unitario=licuadora.precio_venta)
        self.venta = confirmar_venta(v, self.cajera)  # S/ 378.00

    def test_la_boleta_separa_el_igv_del_total(self):
        self.client.login(username='mquispe', password='electrohogar2026')
        r = self.client.get(reverse('ventas:boleta', args=[self.venta.pk]))
        self.assertEqual(r.context['base'], Decimal('320.34'))
        self.assertEqual(r.context['igv'], Decimal('57.66'))
        self.assertContains(r, 'Licuadora 1,5 L')

    def test_el_gerente_ve_cualquier_boleta(self):
        self.client.login(username='rdelgado', password='electrohogar2026')
        self.assertEqual(self.client.get(reverse('ventas:boleta', args=[self.venta.pk])).status_code, 200)

    def test_otra_cajera_no_ve_la_boleta_ajena(self):
        otra = get_user_model().objects.create_user('otra', password='x')
        otra.groups.add(*self.cajera.groups.all())
        self.client.login(username='otra', password='x')
        self.assertEqual(self.client.get(reverse('ventas:boleta', args=[self.venta.pk])).status_code, 403)

    def test_una_venta_sin_cobrar_no_tiene_boleta(self):
        sin_cobrar = Venta.objects.create(cajero=self.cajera)
        self.client.login(username='mquispe', password='electrohogar2026')
        self.assertEqual(self.client.get(reverse('ventas:boleta', args=[sin_cobrar.pk])).status_code, 404)

    def test_al_cobrar_se_ofrece_la_boleta_una_sola_vez(self):
        self.client.login(username='mquispe', password='electrohogar2026')
        licuadora = Producto.objects.get(codigo='PEQ-001')
        self.client.post(reverse('ventas:agregar', args=[licuadora.pk]))
        self.client.post(reverse('ventas:cobrar'))
        nueva = Venta.objects.filter(estado=Venta.CONFIRMADA).latest('pk')
        r = self.client.get(reverse('ventas:venta'))
        self.assertContains(r, reverse('ventas:boleta', args=[nueva.pk]))
        self.assertNotContains(self.client.get(reverse('ventas:venta')), 'Imprimir boleta')


class FiltroPorCategoria(TestCase):
    @classmethod
    def setUpTestData(cls):
        from io import StringIO

        from django.core.management import call_command
        call_command('cargar_demo', stdout=StringIO())

    def test_la_venta_se_filtra_por_categoria(self):
        self.client.login(username='mquispe', password='electrohogar2026')
        tv = Producto.objects.get(codigo='TV-001').categoria
        r = self.client.get(reverse('ventas:venta'), {'cat': tv.pk})
        self.assertEqual({p.categoria for p in r.context['productos']}, {tv})
        self.assertEqual(len(r.context['productos']), 2)

    def test_agregar_conserva_la_categoria_elegida(self):
        self.client.login(username='mquispe', password='electrohogar2026')
        p = Producto.objects.get(codigo='TV-001')
        r = self.client.post(reverse('ventas:agregar', args=[p.pk]), {'cat': p.categoria.pk})
        self.assertRedirects(r, reverse('ventas:venta') + f'?cat={p.categoria.pk}')

    def test_el_inventario_se_filtra_por_categoria(self):
        self.client.login(username='jflores', password='electrohogar2026')
        cocinas = Producto.objects.get(codigo='COC-001').categoria
        r = self.client.get(reverse('inventario:productos'), {'cat': cocinas.pk})
        self.assertEqual({p.codigo for p in r.context['productos']}, {'COC-001', 'COC-002'})


class CifrasDelPanel(TestCase):
    def test_el_cambio_frente_a_ayer(self):
        self.assertEqual(cambio_porcentual(Decimal('150'), Decimal('100')), 50)
        self.assertEqual(cambio_porcentual(Decimal('80'), Decimal('100')), -20)
        self.assertIsNone(cambio_porcentual(Decimal('80'), Decimal('0')))

    def test_una_semana_sin_ventas_no_divide_entre_cero(self):
        semana = semana_hasta(timezone.localdate(), Venta.objects.cobradas())
        self.assertEqual([s['alto'] for s in semana], [0] * 7)
        self.assertTrue(semana[-1]['es_hoy'])
