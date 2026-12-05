"""Cifras de ventas para el historial y el panel del gerente. Solo leen, no cambian nada."""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.db.models.functions import TruncDate

from inventario.models import Producto

from .models import DetalleVenta, Venta

GANANCIA = ExpressionWrapper(F('cantidad') * (F('precio_unitario') - F('producto__costo')),
                             output_field=DecimalField(max_digits=12, decimal_places=2))
DIAS_SEMANA = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom']


def resumen_del_dia(del_dia):
    """Lo cobrado, lo anulado, el cuadre de cada caja y lo vendido por producto."""
    cobradas = del_dia.cobradas()
    return {
        'cobrado': cobradas.cobrado(),
        'cuantas': cobradas.count(),
        'anuladas': del_dia.filter(estado=Venta.ANULADA).aggregate(n=Count('id'), t=Sum('total')),
        'por_caja': cobradas.values('cajero__first_name', 'cajero__username')
                            .annotate(n=Count('id'), t=Sum('total')).order_by('-t'),
        'por_producto': DetalleVenta.objects.filter(venta__in=cobradas).por_producto(),
    }


def semana_hasta(hoy, cobradas):
    """Lo cobrado en cada uno de los últimos 7 días, con el alto de su barra en porcentaje."""
    desde = hoy - timedelta(days=6)
    por_dia = dict(cobradas.filter(fecha__date__gte=desde).annotate(d=TruncDate('fecha'))
                   .values_list('d').annotate(t=Sum('total')))
    semana = []
    for i in range(7):
        dia = desde + timedelta(days=i)
        semana.append({'nombre': DIAS_SEMANA[dia.weekday()], 'total': por_dia.get(dia, Decimal('0')),
                       'es_hoy': dia == hoy})
    mayor = max(s['total'] for s in semana)
    for s in semana:
        # la barra mas baja con ventas igual se ve
        s['alto'] = max(round(s['total'] / mayor * 100), 4) if s['total'] else 0
    return semana


def cambio_porcentual(hoy, ayer):
    """Cuánto subió o bajó lo cobrado frente a ayer. None si ayer no hubo ventas."""
    return int(round((hoy - ayer) / ayer * 100)) if ayer else None


def panel_de(hoy):
    cobradas = Venta.objects.cobradas()
    de_hoy = cobradas.del_dia(hoy)
    cobrado = de_hoy.cobrado()
    cuantas = de_hoy.count()
    cambio = cambio_porcentual(cobrado, cobradas.del_dia(hoy - timedelta(days=1)).cobrado())
    semana = semana_hasta(hoy, cobradas)
    por_pedir = Producto.objects.activos().por_pedir()
    de_la_semana = DetalleVenta.objects.filter(venta__in=cobradas.filter(fecha__date__gte=hoy - timedelta(days=6)))
    return {
        'hoy': hoy,
        'cobrado': cobrado,
        'cuantas': cuantas,
        'ticket': cobrado / cuantas if cuantas else Decimal('0'),
        'ganancia': DetalleVenta.objects.filter(venta__in=de_hoy).aggregate(g=Sum(GANANCIA))['g'] or Decimal('0'),
        'cambio': cambio,
        'cambio_abs': abs(cambio) if cambio is not None else None,
        'semana': semana,
        'total_semana': sum((s['total'] for s in semana), Decimal('0')),
        'mas_vendidos': de_la_semana.por_producto()[:5],
        'por_pedir': por_pedir.order_by('stock_actual', 'nombre')[:6],
        'cuantos_por_pedir': por_pedir.count(),
        'recientes': de_hoy.select_related('cajero').con_unidades()[:5],
        'anuladas': Venta.objects.filter(estado=Venta.ANULADA).del_dia(hoy).count(),
    }
