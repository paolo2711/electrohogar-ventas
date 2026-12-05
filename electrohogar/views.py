from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from inventario.roles import CAJERO, GERENTE, INVENTARIO, rol_de

PANTALLA_DE = {
    CAJERO: 'ventas:venta',
    INVENTARIO: 'inventario:productos',
    GERENTE: 'ventas:panel',
}


@login_required
def inicio(request):
    """Lleva a cada uno a la pantalla de su rol. Sin rol, le dice que hable con el gerente."""
    pantalla = PANTALLA_DE.get(rol_de(request.user))
    return redirect(pantalla) if pantalla else render(request, 'inicio.html')
