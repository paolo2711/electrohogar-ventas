from decimal import Decimal

from django import template

register = template.Library()

# Icono de cada categoría: se busca por la palabra que aparezca en su nombre.
ICONOS = [
    ('refriger', '🧊'), ('lavad', '🫧'), ('cocina', '🔥'), ('microond', '♨️'),
    ('televis', '📺'), ('terma', '🚿'), ('pequeñ', '🔌'), ('aspirad', '🧹'),
]


@register.filter
def soles(monto):
    """2199 -> 'S/ 2 199.00'. Miles separados con espacio fino, como en una boleta."""
    entero, dec = f'{Decimal(monto or 0):,.2f}'.split('.')
    return f'S/ {entero.replace(",", " ")}.{dec}'


@register.filter
def icono(categoria):
    """El emoji de la categoría de un producto (o su nombre), 📦 si no hay uno propio."""
    nombre = str(categoria or '').lower()
    return next((emoji for palabra, emoji in ICONOS if palabra in nombre), '📦')


@register.filter
def tono(categoria):
    """Un matiz de 0 a 359 que siempre es el mismo para la misma categoría."""
    return sum(ord(c) * (i + 1) for i, c in enumerate(str(categoria or ''))) % 360
