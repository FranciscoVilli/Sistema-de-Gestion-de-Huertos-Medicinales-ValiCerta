from .access import es_ministerio_trabajo


def ministerio_trabajo(request):
    if not request.user.is_authenticated:
        return {}
    return {"es_ministerio_trabajo": es_ministerio_trabajo(request.user)}
