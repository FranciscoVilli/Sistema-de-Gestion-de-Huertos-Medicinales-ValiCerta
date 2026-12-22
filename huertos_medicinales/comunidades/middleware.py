from django.http import Http404
from django.shortcuts import redirect
from django.urls import resolve
from django.urls import reverse

from .access import es_ministerio_trabajo

# El Ministerio de Trabajo solo necesita la auditoria y lo minimo para manejar su
# propia cuenta (iniciar/cerrar sesion, cambiar contraseña, MFA).
VISTAS_PERMITIDAS = {"comunidades:auditoria", "home"}
PREFIJOS_PERMITIDOS = ("account_", "mfa_", "users:")


class RestringirMinisterioTrabajoMiddleware:
    """Cualquier URL fuera de la auditoria nacional redirige de vuelta a ella."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and es_ministerio_trabajo(request.user):
            try:
                vista = resolve(request.path_info).view_name
            except Http404:
                vista = ""
            if vista not in VISTAS_PERMITIDAS and not vista.startswith(
                PREFIJOS_PERMITIDOS,
            ):
                return redirect(reverse("comunidades:auditoria"))
        return self.get_response(request)
