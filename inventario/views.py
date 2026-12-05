"""Productos y stock (casos de uso CU05 a CU07): todos consultan, el encargado y el gerente registran."""
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import MovimientoForm
from .models import Categoria, MovimientoStock, Producto
from .servicios import ajustar_a_conteo, registrar_movimiento

MOVIMIENTOS_EN_KARDEX = 15
# nombre corto para la columna angosta del kardex
CORTO = {MovimientoStock.INGRESO: 'Ingreso', MovimientoStock.AJUSTE: 'Ajuste',
         MovimientoStock.VENTA: 'Venta', MovimientoStock.ANULACION: 'Anulación'}
FILTROS = ('q', 'ver', 'cat')


def kardex(producto):
    """Últimos movimientos del producto con el saldo que quedó después de cada uno."""
    saldo = producto.stock_actual
    filas = []
    for m in producto.movimientos.select_related('usuario')[:MOVIMIENTOS_EN_KARDEX]:
        filas.append({'mov': m, 'que': CORTO[m.tipo], 'saldo': saldo})
        saldo -= m.cantidad
    return filas


def lista_filtrada(activos, q, ver, cat):
    lista = activos.select_related('categoria')
    if ver == 'pedir':
        lista = lista.por_pedir()
    if cat:
        lista = lista.filter(categoria_id=cat)
    if q:
        lista = lista.buscar(q)
    return lista.order_by('codigo')


def pantalla(request, producto=None, form=None, status=200):
    q = request.GET.get('q', '').strip()
    ver = request.GET.get('ver', '')
    cat = int(request.GET['cat']) if request.GET.get('cat', '').isdigit() else None
    activos = Producto.objects.activos()
    if producto is None and request.GET.get('p', '').isdigit():
        producto = activos.filter(pk=request.GET['p']).first()
    return render(request, 'inventario/productos.html', {
        'q': q, 'ver': ver, 'cat': cat,
        'categorias': Categoria.objects.con_productos(),
        'productos': lista_filtrada(activos, q, ver, cat),
        'total_activos': activos.count(),
        'total_por_pedir': activos.por_pedir().count(),
        'producto': producto,
        'kardex': kardex(producto) if producto else [],
        'form': form or MovimientoForm(),
        'puede_registrar': request.user.has_perm('inventario.add_movimientostock'),
    }, status=status)


@login_required
@permission_required('inventario.view_movimientostock', raise_exception=True)
def productos(request):
    return pantalla(request)


@require_POST
@login_required
@permission_required('inventario.add_movimientostock', raise_exception=True)
def movimiento(request, producto_id):
    producto = get_object_or_404(Producto.objects.activos(), pk=producto_id)
    form = MovimientoForm(request.POST)
    if not form.is_valid():
        return pantalla(request, producto, form, status=400)

    tipo, cantidad = form.cleaned_data['tipo'], form.cleaned_data['cantidad']
    motivo = form.cleaned_data['motivo'].strip()
    antes = producto.stock_actual
    if tipo == MovimientoStock.INGRESO:
        registrar_movimiento(producto, tipo, cantidad, request.user, motivo)
        messages.success(request, f'Entraron {cantidad} de {producto}. Ahora hay {antes + cantidad}.')
    elif ajustar_a_conteo(producto, cantidad, request.user, motivo):
        messages.success(request, f'Ajustado {producto}: el sistema tenía {antes} y se contaron {cantidad}.')
    else:
        messages.warning(request, f'El conteo de {producto} coincide con el sistema; no se registró nada.')

    filtros = {k: request.GET[k] for k in FILTROS if request.GET.get(k)}
    return redirect(reverse('inventario:productos') + '?' + urlencode({**filtros, 'p': producto.pk}))
