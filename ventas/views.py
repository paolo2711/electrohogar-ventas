"""Pantallas de ventas: la venta del cajero (CU10 y CU11) y las ventas del día del gerente (CU12)."""
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from inventario.models import Categoria, Producto
from inventario.servicios import StockInsuficiente

from .models import DetalleVenta, Venta
from .servicios import VentaNoValida, anular_venta, confirmar_venta
from .templatetags.caja import soles

CLAVE = 'venta_en_curso'
ULTIMA = 'ultima_venta'


def venta_en_curso(request, crear=False):
    """La venta registrada que el cajero está armando, guardada en su sesión."""
    venta = Venta.objects.filter(pk=request.session.get(CLAVE), cajero=request.user,
                                 estado=Venta.REGISTRADA).first()
    if venta is None and crear:
        venta = Venta.objects.create(cajero=request.user)
        request.session[CLAVE] = venta.pk
    return venta


def categorias_con_productos():
    """Las categorías que tienen productos activos, con cuántos son."""
    return (Categoria.objects.annotate(n=Count('productos', filter=Q(productos__activo=True)))
            .filter(n__gt=0))


@permission_required('ventas.add_venta', raise_exception=True)
def venta(request):
    q = request.GET.get('q', '').strip()
    cat = request.GET.get('cat', '')
    cat = int(cat) if cat.isdigit() else None
    productos = Producto.objects.filter(activo=True).select_related('categoria')
    if q:
        productos = productos.filter(Q(codigo__icontains=q) | Q(nombre__icontains=q) |
                                     Q(marca__icontains=q) | Q(modelo__icontains=q))
    if cat:
        productos = productos.filter(categoria_id=cat)
    actual = venta_en_curso(request)
    detalles = list(actual.detalles.select_related('producto', 'producto__categoria')) if actual else []
    # La última venta cobrada, para ofrecer su boleta una sola vez.
    ultima = Venta.objects.filter(pk=request.session.pop(ULTIMA, None), cajero=request.user,
                                  estado=Venta.CONFIRMADA).first()
    # Lo que ya cobró hoy, para que una venta no "desaparezca" al terminarla (#67).
    de_hoy = Venta.objects.filter(cajero=request.user, fecha__date=timezone.localdate(),
                                  estado__in=[Venta.CONFIRMADA, Venta.ANULADA])
    return render(request, 'ventas/venta.html', {
        'q': q,
        'cat': cat,
        'categorias': categorias_con_productos(),
        'productos': productos[:20],
        'venta': actual,
        'detalles': detalles,
        'total': sum((d.subtotal for d in detalles), 0),
        'unidades': sum(d.cantidad for d in detalles),
        'ultima': ultima,
        'de_hoy': de_hoy.annotate(unidades=Sum('detalles__cantidad')).order_by('-fecha')[:6],
        'de_hoy_cuantas': de_hoy.filter(estado=Venta.CONFIRMADA).count(),
        'de_hoy_cobrado': de_hoy.filter(estado=Venta.CONFIRMADA).aggregate(t=Sum('total'))['t'] or 0,
    })


@require_POST
@permission_required('ventas.add_venta', raise_exception=True)
def agregar(request, producto_id):
    producto = get_object_or_404(Producto, pk=producto_id, activo=True)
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
    return redirect_a_venta(request)


@require_POST
@permission_required('ventas.add_venta', raise_exception=True)
def quitar(request, detalle_id):
    """Resta una unidad; si era la última, saca el producto de la venta."""
    actual = venta_en_curso(request)
    detalle = get_object_or_404(DetalleVenta, pk=detalle_id, venta=actual)
    if detalle.cantidad > 1 and request.POST.get('todo') != '1':
        detalle.cantidad -= 1
        detalle.save(update_fields=['cantidad'])
    else:
        detalle.delete()
    return redirect_a_venta(request)


@require_POST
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
        del request.session[CLAVE]
        request.session[ULTIMA] = cobrada.pk
        messages.success(request, f'Venta {cobrada.pk:04d} cobrada por {soles(cobrada.total)}. Ya puedes emitir la boleta.')
    return redirect('ventas:venta')


def redirect_a_venta(request):
    """Vuelve a la venta conservando la búsqueda y la categoría que tenía el cajero."""
    filtros = {k: request.POST.get(k, '') for k in ('q', 'cat') if request.POST.get(k, '')}
    return redirect(reverse('ventas:venta') + (f'?{urlencode(filtros)}' if filtros else ''))


def dia_pedido(request):
    """El día que pidió ver el gerente (?dia=AAAA-MM-DD), o hoy."""
    try:
        return date.fromisoformat(request.GET.get('dia', ''))
    except ValueError:
        return timezone.localdate()


@permission_required('ventas.view_venta', raise_exception=True)
def del_dia(request):
    """Ventas (CU13): cada uno ve las suyas; el gerente ve las de todos y busca por número, cajero o producto."""
    todas = request.user.has_perm('ventas.change_venta')
    visibles = Venta.objects.filter(estado__in=[Venta.CONFIRMADA, Venta.ANULADA])
    if not todas:
        visibles = visibles.filter(cajero=request.user)

    # Buscar por número lleva directo al día de esa venta, con la venta abierta.
    numero = request.GET.get('n', '').strip().lstrip('0')
    if numero.isdigit():
        venta = visibles.filter(pk=numero).first()
        if venta:
            return redirect(reverse('ventas:del_dia') + '?' + urlencode(
                {'dia': timezone.localtime(venta.fecha).date().isoformat(), 'v': venta.pk}))
        messages.warning(request, f'No hay una venta N.º {int(numero):04d}' + ('.' if todas else ' tuya.'))

    dia = dia_pedido(request)
    del_dia = visibles.filter(fecha__date=dia)
    cajero = request.GET.get('cajero', '')
    producto = request.GET.get('producto', '').strip()
    filtrada = del_dia
    if todas and cajero.isdigit():
        filtrada = filtrada.filter(cajero_id=cajero)
    if producto:
        con_producto = DetalleVenta.objects.filter(
            Q(producto__nombre__icontains=producto) | Q(producto__marca__icontains=producto) |
            Q(producto__modelo__icontains=producto) | Q(producto__codigo__icontains=producto)).values('venta_id')
        filtrada = filtrada.filter(pk__in=con_producto)
    ventas = filtrada.select_related('cajero').annotate(unidades=Sum('detalles__cantidad'))
    cobradas = del_dia.filter(estado=Venta.CONFIRMADA)
    elegida = del_dia.select_related('cajero', 'anulada_por').filter(pk=request.GET.get('v')).first() if request.GET.get('v', '').isdigit() else None
    return render(request, 'ventas/del_dia.html', {
        'todas': todas,
        'cajeros': get_user_model().objects.filter(ventas__fecha__date=dia).distinct().order_by('first_name') if todas else [],
        'cajero': int(cajero) if cajero.isdigit() else None,
        'producto': producto,
        'filtrando': bool(producto or (todas and cajero.isdigit())),
        'dia': dia,
        'hoy': timezone.localdate(),
        'anterior': dia - timedelta(days=1),
        'siguiente': dia + timedelta(days=1),
        'ventas': ventas,
        'cobrado': cobradas.aggregate(t=Sum('total'))['t'] or 0,
        'cuantas': cobradas.count(),
        'anuladas': del_dia.filter(estado=Venta.ANULADA).aggregate(n=Count('id'), t=Sum('total')),
        # Para el cuadre de caja: lo que cobró cada cajero.
        'por_caja': cobradas.values('cajero__first_name', 'cajero__username')
                            .annotate(n=Count('id'), t=Sum('total')).order_by('-t'),
        # Qué se llevó la gente ese día: lo más vendido primero (#62). Las anuladas no entran.
        'por_producto': DetalleVenta.objects.filter(venta__in=cobradas)
                                    .values('producto__nombre', 'producto__marca', 'producto__modelo')
                                    .annotate(unidades=Sum('cantidad'),
                                              importe=Sum(ExpressionWrapper(
                                                  F('cantidad') * F('precio_unitario'),
                                                  output_field=DecimalField(max_digits=12, decimal_places=2))))
                                    .order_by('-unidades', '-importe'),
        'elegida': elegida,
        'detalles': elegida.detalles.select_related('producto') if elegida else [],
    })


IMPORTE = ExpressionWrapper(F('cantidad') * F('precio_unitario'),
                            output_field=DecimalField(max_digits=12, decimal_places=2))
GANANCIA = ExpressionWrapper(F('cantidad') * (F('precio_unitario') - F('producto__costo')),
                             output_field=DecimalField(max_digits=12, decimal_places=2))
DIAS_SEMANA = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom']


@permission_required('ventas.change_venta', raise_exception=True)
def panel(request):
    """El resumen del gerente: cómo va hoy, la última semana y qué falta pedir."""
    hoy = timezone.localdate()
    ayer = hoy - timedelta(days=1)
    desde = hoy - timedelta(days=6)
    cobradas = Venta.objects.filter(estado=Venta.CONFIRMADA)
    de_hoy = cobradas.filter(fecha__date=hoy)

    cobrado = de_hoy.aggregate(t=Sum('total'))['t'] or Decimal('0')
    cuantas = de_hoy.count()
    cobrado_ayer = cobradas.filter(fecha__date=ayer).aggregate(t=Sum('total'))['t'] or Decimal('0')
    # Contra ayer, en porcentaje; sin ventas ayer no hay con qué comparar.
    cambio = int(round((cobrado - cobrado_ayer) / cobrado_ayer * 100)) if cobrado_ayer else None

    por_dia = {f['d']: f['t'] for f in cobradas.filter(fecha__date__gte=desde).annotate(d=TruncDate('fecha'))
               .values('d').annotate(t=Sum('total'))}
    semana = []
    for i in range(7):
        d = desde + timedelta(days=i)
        semana.append({'dia': d, 'nombre': DIAS_SEMANA[d.weekday()], 'total': por_dia.get(d, Decimal('0')),
                       'es_hoy': d == hoy})
    mayor = max((s['total'] for s in semana), default=0)
    for s in semana:
        s['alto'] = max(round(s['total'] / mayor * 100), 4) if mayor and s['total'] else 0

    de_la_semana = DetalleVenta.objects.filter(venta__in=cobradas.filter(fecha__date__gte=desde))
    por_pedir = Producto.objects.filter(activo=True, stock_actual__lte=F('stock_minimo'))
    return render(request, 'ventas/panel.html', {
        'hoy': hoy,
        'cobrado': cobrado,
        'cuantas': cuantas,
        'ticket': cobrado / cuantas if cuantas else Decimal('0'),
        'ganancia': DetalleVenta.objects.filter(venta__in=de_hoy).aggregate(g=Sum(GANANCIA))['g'] or Decimal('0'),
        'cambio': cambio,
        'cambio_abs': abs(cambio) if cambio is not None else None,
        'semana': semana,
        'total_semana': sum((s['total'] for s in semana), Decimal('0')),
        'mas_vendidos': de_la_semana.values('producto__nombre', 'producto__marca', 'producto__modelo',
                                            'producto__categoria__nombre')
                                    .annotate(unidades=Sum('cantidad'), importe=Sum(IMPORTE))
                                    .order_by('-unidades', '-importe')[:5],
        'por_pedir': por_pedir.select_related('categoria').order_by('stock_actual', 'nombre')[:6],
        'cuantos_por_pedir': por_pedir.count(),
        'recientes': de_hoy.select_related('cajero').annotate(unidades=Sum('detalles__cantidad'))[:5],
        'anuladas': Venta.objects.filter(estado=Venta.ANULADA, fecha__date=hoy).count(),
    })


@login_required
def boleta(request, venta_id):
    """La boleta de una venta cobrada, lista para imprimir. El cajero ve solo las suyas."""
    venta = get_object_or_404(Venta.objects.select_related('cajero', 'anulada_por'), pk=venta_id,
                              estado__in=[Venta.CONFIRMADA, Venta.ANULADA])
    es_su_venta = venta.cajero_id == request.user.pk and request.user.has_perm('ventas.add_venta')
    if not (request.user.has_perm('ventas.change_venta') or es_su_venta):
        raise PermissionDenied
    # Los precios ya incluyen el IGV: se separa para mostrarlo, no se suma encima.
    base = (venta.total / Decimal('1.18')).quantize(Decimal('0.01'))
    return render(request, 'ventas/boleta.html', {
        'venta': venta,
        'detalles': venta.detalles.select_related('producto'),
        'base': base,
        'igv': venta.total - base,
    })


@require_POST
@permission_required('ventas.change_venta', raise_exception=True)
def anular(request, venta_id):
    venta = get_object_or_404(Venta, pk=venta_id)
    motivo = request.POST.get('motivo', '').strip()
    try:
        anular_venta(venta, request.user, motivo)
    except VentaNoValida as e:
        messages.error(request, f'No se anuló: {e}.')
    else:
        messages.success(request, f'Venta {venta.pk:04d} anulada. Los productos volvieron al stock.')
    dia = timezone.localtime(venta.fecha).date()
    return redirect(reverse('ventas:del_dia') + '?' + urlencode({'dia': dia.isoformat(), 'v': venta.pk}))
