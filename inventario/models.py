from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class CategoriaQuerySet(models.QuerySet):
    def con_productos(self):
        activos = models.Count('productos', filter=models.Q(productos__activo=True))
        return self.annotate(n=activos).filter(n__gt=0)


class Categoria(models.Model):
    nombre = models.CharField(max_length=60, unique=True)

    objects = CategoriaQuerySet.as_manager()

    class Meta:
        verbose_name = 'categoría'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class ProductoQuerySet(models.QuerySet):
    def activos(self):
        return self.filter(activo=True)

    def buscar(self, texto):
        return self.filter(models.Q(codigo__icontains=texto) | models.Q(nombre__icontains=texto) |
                           models.Q(marca__icontains=texto) | models.Q(modelo__icontains=texto))

    def por_pedir(self):
        return self.filter(stock_actual__lte=models.F('stock_minimo'))


class Producto(models.Model):
    codigo = models.CharField('código', max_length=20, unique=True)
    nombre = models.CharField(max_length=120)
    marca = models.CharField(max_length=60)
    modelo = models.CharField(max_length=60)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name='productos',
                                  verbose_name='categoría')
    precio_venta = models.DecimalField(
        'precio de venta', max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'), 'El precio debe ser mayor que cero.')])
    costo = models.DecimalField(max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(Decimal('0.01'), 'El costo debe ser mayor que cero.')])
    # El stock no se edita a mano: cambia solo con un MovimientoStock.
    stock_actual = models.PositiveIntegerField('stock actual', default=0, editable=False)
    stock_minimo = models.PositiveIntegerField('stock mínimo', default=0)
    imagen = models.ImageField(upload_to='productos/', blank=True)
    # Un producto con ventas no se borra, se desactiva.
    activo = models.BooleanField(default=True)

    objects = ProductoQuerySet.as_manager()

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return f'{self.nombre} {self.marca} {self.modelo}'

    def clean(self):
        # precio bajo el costo casi siempre es un error al digitar
        if self.precio_venta is not None and self.costo is not None and self.precio_venta < self.costo:
            raise ValidationError({'precio_venta': 'El precio de venta no puede ser menor que el costo.'})

    @property
    def bajo_minimo(self):
        return self.stock_actual <= self.stock_minimo


class MovimientoStock(models.Model):
    INGRESO = 'ingreso'
    AJUSTE = 'ajuste'
    VENTA = 'venta'
    ANULACION = 'anulacion'
    TIPOS = [
        (INGRESO, 'Ingreso de mercadería'),
        (AJUSTE, 'Ajuste por conteo'),
        (VENTA, 'Venta'),
        (ANULACION, 'Anulación de venta'),
    ]

    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name='movimientos')
    tipo = models.CharField(max_length=10, choices=TIPOS)
    cantidad = models.IntegerField(help_text='Positiva si entran unidades, negativa si salen.')
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, editable=False)
    fecha = models.DateTimeField(auto_now_add=True)
    motivo = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = 'movimiento de stock'
        verbose_name_plural = 'movimientos de stock'
        ordering = ['-fecha']

    def __str__(self):
        return f'{self.get_tipo_display()} {self.cantidad:+d} · {self.producto}'
