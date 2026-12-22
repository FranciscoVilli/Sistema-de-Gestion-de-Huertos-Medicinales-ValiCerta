"""Estadísticas agregadas de todas las comunidades, para el Ministerio de Trabajo."""

from . import gamificacion
from .models import Comunidad
from .models import Miembro

# Estado -> clase CSS de color (ver static/css/community-auditoria.css).
ESTADO_COMUNIDAD_COLOR = {
    Comunidad.Estado.PUBLICADA: "status-good",
    Comunidad.Estado.PENDIENTE: "status-warning",
    Comunidad.Estado.RETIRADA: "status-critical",
}
ESTADO_MIEMBRO_COLOR = {
    Miembro.Estado.APROBADA: "status-good",
    Miembro.Estado.SOLICITADA: "status-warning",
    Miembro.Estado.RETIRADA: "status-critical",
}


def resumen_nacional():
    comunidades = list(Comunidad.objects.all())
    por_estado = [
        {
            "valor": valor,
            "label": label,
            "color": ESTADO_COMUNIDAD_COLOR[valor],
            "total": sum(1 for c in comunidades if c.estado == valor),
        }
        for valor, label in Comunidad.Estado.choices
    ]
    por_provincia = {}
    for c in comunidades:
        provincia = c.provincia.strip() or "Sin provincia"
        por_provincia[provincia] = por_provincia.get(provincia, 0) + 1
    comunidades_por_provincia = sorted(
        por_provincia.items(),
        key=lambda par: (-par[1], par[0].casefold()),
    )

    miembros = Miembro.objects.select_related("comunidad")
    miembros_por_estado = [
        {
            "valor": valor,
            "label": label,
            "color": ESTADO_MIEMBRO_COLOR[valor],
            "total": miembros.filter(estado=valor).count(),
        }
        for valor, label in Miembro.Estado.choices
    ]
    aprobados = list(miembros.filter(estado=Miembro.Estado.APROBADA))

    total_actividades = sum(
        gamificacion.contar_actividades(m.usuario_id) for m in aprobados
    )
    total_observaciones = sum(
        gamificacion.contar_observaciones(m.usuario_id) for m in aprobados
    )
    total_talentos = sum(
        gamificacion.contar_talentos_certificados(m) for m in aprobados
    )
    total_puntos = sum(m.puntos for m in aprobados)

    comunidades_tabla = sorted(
        (
            {
                "comunidad": c,
                "miembros_aprobados": sum(
                    1 for m in aprobados if m.comunidad_id == c.pk
                ),
                "puntos": c.puntos,
            }
            for c in comunidades
        ),
        key=lambda fila: -fila["puntos"],
    )

    return {
        "total_comunidades": len(comunidades),
        "por_estado": por_estado,
        "comunidades_por_provincia": comunidades_por_provincia,
        "total_miembros": miembros.count(),
        "miembros_por_estado": miembros_por_estado,
        "total_actividades": total_actividades,
        "total_observaciones": total_observaciones,
        "total_talentos": total_talentos,
        "total_puntos": total_puntos,
        "comunidades_tabla": comunidades_tabla,
    }
