from .access import es_ministerio_trabajo
from .access import es_validador_msp


def ministerio_trabajo(request):
    if not request.user.is_authenticated:
        return {}
    return {
        "es_ministerio_trabajo": es_ministerio_trabajo(request.user),
        "es_validador_msp": es_validador_msp(request.user),
    }
