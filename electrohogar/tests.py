from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .entorno import base_desde_url


class InicioDeSesion(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('cargar_demo', stdout=StringIO())

    def test_clave_incorrecta_muestra_el_aviso(self):
        r = self.client.post(reverse('entrar'), {'username': 'mquispe', 'password': 'otra'})
        self.assertContains(r, 'Usuario o clave incorrectos')

    def test_el_gerente_entra_a_su_panel(self):
        r = self.client.post(reverse('entrar'), {'username': 'rdelgado', 'password': 'electrohogar2026'}, follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse('ventas:panel'))

    def test_sin_rol_se_le_explica_que_pida_uno(self):
        get_user_model().objects.create_user('nuevo', password='x')
        self.client.login(username='nuevo', password='x')
        self.assertContains(self.client.get(reverse('inicio')), 'no tiene un rol asignado')

    def test_sin_sesion_lo_manda_a_entrar(self):
        r = self.client.get(reverse('inicio'))
        self.assertRedirects(r, reverse('entrar') + '?next=/')

    def test_sin_sesion_ninguna_pantalla_queda_en_blanco(self):
        for nombre in ('ventas:venta', 'ventas:del_dia', 'ventas:panel', 'inventario:productos'):
            url = reverse(nombre)
            self.assertRedirects(self.client.get(url), reverse('entrar') + f'?next={url}', msg_prefix=nombre)


class ModeloDeDatos(TestCase):
    def test_el_esquema_documentado_coincide_con_los_modelos(self):
        """Si cambia un modelo, hay que volver a correr docs/diseno/datos.py."""
        import importlib.util
        from pathlib import Path

        ruta = Path(__file__).resolve().parents[1] / 'docs' / 'diseno' / 'datos.py'
        spec = importlib.util.spec_from_file_location('datos', ruta)
        datos = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(datos)
        guardado = (ruta.parent / 'datos' / 'esquema.sql').read_text(encoding='utf-8')
        self.assertEqual(datos.esquema_sql(), guardado, 'esquema.sql está desactualizado: corre docs/diseno/datos.py')


class Estilos(TestCase):
    def test_toda_variable_usada_en_los_estilos_esta_definida(self):
        """Si se borra una variable de base.css, las pruebas no lo notaban (#64)."""
        import re
        from pathlib import Path

        css = Path(__file__).resolve().parents[1] / 'static' / 'css'
        definidas = set(re.findall(r'(--[\w-]+)\s*:', (css / 'base.css').read_text(encoding='utf-8')))
        for archivo in css.glob('*.css'):
            usadas = set(re.findall(r'var\((--[\w-]+)\)', archivo.read_text(encoding='utf-8')))
            self.assertFalse(usadas - definidas, f'{archivo.name} usa variables que no existen')


class BaseDesdeUrl(TestCase):
    def test_lee_la_cadena_de_neon(self):
        base = base_desde_url('postgresql://tienda:cl%40ve@ep-algo.neon.tech/electrohogar?sslmode=require')
        self.assertEqual(base['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual((base['NAME'], base['USER'], base['PASSWORD']), ('electrohogar', 'tienda', 'cl@ve'))
        self.assertEqual((base['HOST'], base['PORT']), ('ep-algo.neon.tech', '5432'))
        self.assertEqual(base['OPTIONS'], {'sslmode': 'require'})

    def test_respeta_el_puerto(self):
        self.assertEqual(base_desde_url('postgres://u:c@localhost:6543/b')['PORT'], '6543')
