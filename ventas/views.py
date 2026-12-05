"""Pantallas de ventas: vender (CU10 y CU11), el historial (CU13), el panel del gerente y la anulación (CU12)."""
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from inventario.models import Categoria, Producto
from inventario.servicios import StockInsuficiente

from .models import DetalleVenta, Venta
from .reportes import panel_de, resumen_del_dia
from .servicios import VentaNoValida, anular_venta, confirmar_venta
from .templatetags.caja import soles

SESION_VENTA = 'venta_en_curso'
SESION_ULTIMA = 'ultima_venta'
PRODUCTOS_A_LA_VISTA = 20
VENTAS_DE_HOY_A_LA_VISTA = 6


def venta_en_curso(request, crear=False):
    """La venta registrada que el cajero está armando, guardada en su sesión."""
    venta = Venta.objects.filter(pk=request.session.get(SESION_VENTA), cajero=request.user,
                                 estado=Venta.REGISTRADA).first()
    if venta is None and crear:
        venta = Venta.objects.create(cajero=request.user)
        request.session[SESION_VENTA] = venta.pk
    return venta


def entero(valor):
    return int(valor) if valor.isdigit() else None


@login_required
@permission_required('ventas.add_venta', raise_exception=True)
def venta(request):
    q = request.GET.get('q', '').strip()
    cat = entero(request.GET.get('cat', ''))
    productos = Producto.objects.activos().select_related('categoria')
    if q:
        productos = productos.buscar(q)
    if cat:
        productos = productos.filter(categoria_id=cat)
    actual = venta_en_curso(request)
    detalles = list(actual.detalles.select_related('producto')) if actual else []
    # la boleta de la venta recien cobrada se ofrece una sola vez
    ultima = Venta.objects.cobradas().filter(pk=request.session.pop(SESION_ULTIMA, None), cajero=request.user).first()
    de_hoy = Venta.objects.cerradas().filter(cajero=request.user).del_dia(timezone.localdate())
    return render(request, 'ventas/venta.html', {
        'q': q,
        'cat': cat,
        'categorias': Categoria.objects.con_productos(),
        'productos': productos[:PRODUCTOS_A_LA_VISTA],
        'venta': actual,
        'detalles': detalles,
        'total': sum((d.subtotal for d in detalles), Decimal('0')),
        'unidades': sum(d.cantidad for d in detalles),
        'ultima': ultima,
        'de_hoy': de_hoy.con_unidades().order_by('-fecha')[:VENTAS_DE_HOY_A_LA_VISTA],
        'de_hoy_cuantas': de_hoy.cobradas().count(),
        'de_hoy_cobrado': de_hoy.cobrado(),
    })


def volver_a_venta(request):
    """Vuelve a la venta con la búsqueda y la categoría que tenía el cajero."""
    filtros = {k: request.POST[k] for k in ('q', 'cat') if request.POST.get(k)}
    return redirect(reverse('ventas:venta') + (f'?{urlencode(filtros)}' if filtros else ''))


@require_POST
@login_required
@permission_required('ventas.add_venta', raise_exception=True)
def agregar(request, producto_id):
    producto = get_object_or_404(Producto.objects.activos(), pk=producto_id)
    actual = venta_en_curso(request, crear=True)
    detalle = actual.detalles.filter(producto=producto).first()
    pedidas = (detalle.cantidad if detalle else 0) + 1
    if pedidas > producto.stock_actual:
        messages.error(request, f'No alcanza el stock: de {producto} quedan {producto.stock_actual}.')
    elif detalle:
        detalle.cantidad = pedidas
        detalle.save(update_fields=['cantidad'])
    else:
        DetalleVenta.objects.create(venta=actual, producto=producto, cantidad=1,
                                    precio_unitario=producto.precio_venta)
    return volver_a_venta(request)


@require_POST
@login_required
@permission_required('ventas.add_venta', raise_exception=True)
def quitar(request, detalle_id):
    """Resta una unidad; si era la última o se pide todo, saca el producto de la venta."""
    detalle = get_object_or_404(DetalleVenta, pk=detalle_id, venta=venta_en_curso(request))
    if detalle.cantidad > 1 and request.POST.get('todo') != '1':
        detalle.cantidad -= 1
        detalle.save(update_fields=['cantidad'])
    else:
        detalle.delete()
    return volver_a_venta(request)


@require_POST
@login_required
@permission_required('ventas.add_venta', raise_exception=True)
def cobrar(request):
    actual = venta_en_curso(request)
    if actual is None:
        messages.error(request, 'No hay productos en la venta.')
        return redirect('ventas:venta')
    try:
        cobrada = confirmar_venta(actual, request.user)
    except StockInsuficiente as e:
        messages.error(request, f'No se cobró: de {e.producto} ya no alcanza el stock. Quítalo o baja la cantidad.')
    except VentaNoValida as e:
        messages.error(request, f'No se cobró: {e}.')
    else:
        del request.session[SESION_VENTA]
        request.session[SESION_ULTIMA] = cobrada.pk
        messages.success(request, f'Venta {cobrada.pk:04d} cobrada por {soles(cobrada.total)}. '
                                  'Ya puedes emitir la boleta.')
    return redirect('ventas:venta')


def dia_pedido(request):
    """El día pedido en ?dia=AAAA-MM-DD, o hoy."""
    try:
        return date.fromisoformat(request.GET.get('dia', ''))
    except ValueError:
        return timezone.localdate()


def url_del_historial(venta):
    """El historial abierto en el día de la venta, con la venta elegida."""
    dia = timezone.localtime(venta.fecha).date()
    return reverse('ventas:del_dia') + '?' + urlencode({'dia': dia.isoformat(), 'v': venta.pk})


def filtrar_ventas(del_dia, cajero, producto):
    if cajero:
        del_dia = del_dia.filter(cajero_id=cajero)
    if producto:
        del_dia = del_dia.filter(pk__in=DetalleVenta.objects.filter(
            producto__in=Producto.objects.buscar(producto)).values('venta_id'))
    return del_dia


@login_required
@permission_required('ventas.view_venta', raise_exception=True)
def del_dia(request):
    """Cada uno ve sus ventas; el gerente ve las de todos y busca por número, cajero o producto."""
    todas = request.user.has_perm('ventas.change_venta')
    visibles = Venta.objects.cerradas()
    if not todas:
        visibles = visibles.filter(cajero=request.user)

    numero = entero(request.GET.get('n', '').strip().lstrip('0'))
    if numero:
        encontrada = visibles.filter(pk=numero).first()
        if encontrada:
            return redirect(url_del_historial(encontrada))
        messages.warning(request, f'No hay una venta N.º {numero:04d}' + ('.' if todas else ' tuya.'))

    dia = dia_pedido(request)
    ventas_del_dia = visibles.del_dia(dia)
    cajero = entero(request.GET.get('cajero', '')) if todas else None
    producto = request.GET.get('producto', '').strip()
    elegida = entero(request.GET.get('v', ''))
    elegida = ventas_del_dia.select_related('cajero', 'anulada_por').filter(pk=elegida).first() if elegida else None
    cajeros = get_user_model().objects.filter(ventas__in=ventas_del_dia).distinct().order_by('first_name')
    return render(request, 'ventas/del_dia.html', {
        'todas': todas,
        'cajeros': cajeros if todas else [],
        'cajero': cajero,
        'producto': producto,
        'filtrando': bool(cajero or producto),
        'dia': dia,
        'hoy': timezone.localdate(),
        'anterior': dia - timedelta(days=1),
        'siguiente': dia + timedelta(days=1),
        'ventas': filtrar_ventas(ventas_del_dia, cajero, producto).select_related('cajero').con_unidades(),
        'elegida': elegida,
        'detalles': elegida.detalles.select_related('producto') if elegida else [],
        **resumen_del_dia(ventas_del_dia),
    })


@login_required
@permission_required('ventas.change_venta', raise_exception=True)
def panel(request):
    """El resumen del gerente: cómo va hoy, la última semana y qué falta pedir."""
    return render(request, 'ventas/panel.html', panel_de(timezone.localdate()))


@login_required
def boleta(request, venta_id):
    """La boleta de una venta cobrada, lista para imprimir. El cajero ve solo las suyas."""
    venta = get_object_or_404(Venta.objects.cerradas().select_related('cajero', 'anulada_por'), pk=venta_id)
    es_su_venta = venta.cajero_id == request.user.pk and request.user.has_perm('ventas.add_venta')
    if not (request.user.has_perm('ventas.change_venta') or es_su_venta):
        raise PermissionDenied
    # los precios ya incluyen el IGV: se separa para mostrarlo, no se suma
    base = (venta.total / Decimal('1.18')).quantize(Decimal('0.01'))
    return render(request, 'ventas/boleta.html', {
        'venta': venta,
        'detalles': venta.detalles.select_related('producto'),
        'base': base,
        'igv': venta.total - base,
    })


@require_POST
@login_required
@permission_required('ventas.change_venta', raise_exception=True)
def anular(request, venta_id):
    venta = get_object_or_404(Venta, pk=venta_id)
    try:
        anular_venta(venta, request.user, request.POST.get('motivo', '').strip())
    except VentaNoValida as e:
        messages.error(request, f'No se anuló: {e}.')
    else:
        messages.success(request, f'Venta {venta.pk:04d} anulada. Los productos volvieron al stock.')
    return redirect(url_del_historial(venta))
