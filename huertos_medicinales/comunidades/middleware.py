from django.http import Http404
from django.shortcuts import redirect
from django.urls import resolve
from django.urls import reverse

from .access import es_ministerio_trabajo
from .access import es_validador_msp

PREFIJOS_PERMITIDOS = ("account_", "mfa_", "users:")

# Cada rol externo solo necesita su propia pantalla y lo minimo para manejar
# su cuenta (iniciar/cerrar sesion, cambiar contraseña, MFA).
ROLES_RESTRINGIDOS = (
    (es_ministerio_trabajo, {"comunidades:auditoria", "home"}, "comunidades:auditoria"),
    (
        es_validador_msp,
        {"comunidades:validacion_msp", "comunidades:validacion_msp_form", "home"},
        "comunidades:validacion_msp",
    ),
)


class RestringirRolesExternosMiddleware:
    """Cualquier URL fuera de la pantalla propia de un rol externo (Ministerio
    de Trabajo, MSP) redirige de vuelta a ella."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated:
            for es_rol, vistas_permitidas, destino in ROLES_RESTRINGIDOS:
                if not es_rol(user):
                    continue
                try:
                    vista = resolve(request.path_info).view_name
                except Http404:
                    vista = ""
                if vista not in vistas_permitidas and not vista.startswith(
                    PREFIJOS_PERMITIDOS,
                ):
                    return redirect(reverse(destino))
                break
        return self.get_response(request)
