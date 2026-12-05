"""Los tres roles del sistema como grupos de Django, con los permisos de cada puesto."""
from django.contrib.auth.models import Group, Permission

GERENTE = 'Gerente'
CAJERO = 'Cajero'
INVENTARIO = 'Encargado de inventario'

# Los roles van en escalera: cada uno puede lo del anterior y algo más, porque en
# una tienda de seis personas el encargado también cobra y el gerente también atiende.
ESCALERA = [CAJERO, INVENTARIO, GERENTE]

# app.codename de lo que cada rol suma al anterior.
PROPIOS = {
    CAJERO: [
        'inventario.view_producto', 'inventario.view_categoria', 'inventario.view_movimientostock',
        'ventas.add_venta', 'ventas.view_venta',
        'ventas.add_detalleventa', 'ventas.change_detalleventa',
        'ventas.delete_detalleventa', 'ventas.view_detalleventa',
    ],
    INVENTARIO: [
        'inventario.add_producto', 'inventario.change_producto',
        'inventario.add_categoria', 'inventario.change_categoria',
        'inventario.add_movimientostock',
    ],
    GERENTE: [
        'ventas.change_venta',
        'auth.add_user', 'auth.change_user', 'auth.view_user', 'auth.view_group',
    ],
}


def permisos_de(rol):
    """Los permisos de un rol: los suyos más los de todos los roles de abajo."""
    hasta = ESCALERA.index(rol) + 1
    return [codigo for r in ESCALERA[:hasta] for codigo in PROPIOS[r]]


def crear_roles():
    """Crea o actualiza los grupos. Se puede correr las veces que haga falta."""
    for nombre in ESCALERA:
        grupo, _ = Group.objects.get_or_create(name=nombre)
        permisos = []
        for codigo in permisos_de(nombre):
            app, codename = codigo.split('.')
            permisos.append(Permission.objects.get(content_type__app_label=app, codename=codename))
        grupo.permissions.set(permisos)


def rol_de(usuario):
    """Nombre del rol más alto del usuario, o None si no tiene ninguno."""
    nombres = set(usuario.groups.values_list('name', flat=True))
    for rol in reversed(ESCALERA):
        if rol in nombres:
            return rol
    return None
