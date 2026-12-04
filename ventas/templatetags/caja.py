from decimal import Decimal

from django import template

register = template.Library()

# Icono Material Symbols de cada categoría: se busca la palabra que aparezca en su nombre.
ICONOS = [
    ('refriger', 'kitchen'), ('lavad', 'local_laundry_service'), ('cocina', 'oven_gen'),
    ('microond', 'microwave'), ('televis', 'tv'), ('terma', 'water_heater'),
    ('pequeñ', 'blender'), ('aspirad', 'vacuum'),
]


@register.filter
def soles(monto):
    """2199 -> 'S/ 2 199.00'. Miles separados con espacio fino, como en una boleta."""
    entero, dec = f'{Decimal(monto or 0):,.2f}'.split('.')
    return f'S/ {entero.replace(",", " ")}.{dec}'


@register.filter
def icono(categoria):
    """El nombre del icono de una categoría (o su nombre), inventory_2 si no hay uno propio."""
    nombre = str(categoria or '').lower()
    return next((simbolo for palabra, simbolo in ICONOS if palabra in nombre), 'inventory_2')


@register.filter
def tono(categoria):
    """Un matiz de 0 a 359 que siempre es el mismo para la misma categoría."""
    return sum(ord(c) * (i + 1) for i, c in enumerate(str(categoria or ''))) % 360
