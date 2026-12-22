import pytest
from django.contrib.auth.models import Group
from django.urls import reverse

from .auditoria import resumen_nacional
from .models import Comunidad
from .models import Miembro

pytestmark = pytest.mark.django_db


def comunidad(django_user_model, responsable=None, **extra):
    if responsable is None:
        responsable = django_user_model.objects.create_user(
            email=f"responsable-{Comunidad.objects.count()}@example.com",
        )
    base = {
        "nombre": "Comunidad de prueba",
        "provincia": "Imbabura",
        "localidad": "Ibarra",
        "descripcion": "x" * 10,
        "encuentro": "x" * 10,
        "estado": Comunidad.Estado.PUBLICADA,
        "responsable": responsable,
    }
    base.update(extra)
    return Comunidad.objects.create(**base)


@pytest.fixture
def ministerio(django_user_model):
    user = django_user_model.objects.create_user(email="ministerio@example.com")
    grupo = Group.objects.create(name="Ministerio de Trabajo")
    user.groups.add(grupo)
    return user


def test_auditoria_requires_ministerio_group(client, django_user_model):
    assert client.get(reverse("comunidades:auditoria")).status_code == 302
    ajeno = django_user_model.objects.create_user(email="ajeno@example.com")
    client.force_login(ajeno)
    response = client.get(reverse("comunidades:auditoria"))
    assert response.status_code == 302
    assert response.url == reverse("comunidades:listado")


def test_auditoria_accessible_to_ministerio(client, ministerio):
    client.force_login(ministerio)
    assert client.get(reverse("comunidades:auditoria")).status_code == 200


def test_navigation_shows_auditoria_link_only_to_ministerio(
    client,
    django_user_model,
    ministerio,
):
    other = django_user_model.objects.create_user(email="otro@example.com")
    client.force_login(other)
    content = client.get(reverse("comunidades:ranking")).content.decode()
    assert "Auditoría" not in content
    client.force_login(ministerio)
    content = client.get(reverse("comunidades:ranking")).content.decode()
    assert "Auditoría" in content


def test_resumen_nacional_counts_across_all_communities(django_user_model):
    pendiente = comunidad(
        django_user_model,
        nombre="Pendiente",
        estado=Comunidad.Estado.PENDIENTE,
    )
    publicada = comunidad(
        django_user_model,
        nombre="Publicada",
        provincia="Loja",
        responsable=pendiente.responsable,
    )
    sin_provincia = comunidad(
        django_user_model,
        nombre="Sin dato",
        provincia="",
        responsable=pendiente.responsable,
    )

    for i, (com, estado) in enumerate(
        [
            (publicada, Miembro.Estado.APROBADA),
            (publicada, Miembro.Estado.SOLICITADA),
            (sin_provincia, Miembro.Estado.RETIRADA),
        ],
    ):
        usuario = django_user_model.objects.create_user(email=f"m{i}@example.com")
        Miembro.objects.create(
            usuario=usuario,
            comunidad=com,
            fecha_nacimiento="1990-01-01",
            estado=estado,
        )

    resumen = resumen_nacional()

    assert resumen["total_comunidades"] == 3
    estados = {fila["valor"]: fila["total"] for fila in resumen["por_estado"]}
    assert estados[Comunidad.Estado.PENDIENTE] == 1
    assert estados[Comunidad.Estado.PUBLICADA] == 2
    assert resumen["total_miembros"] == 3
    miembros_estados = {
        fila["valor"]: fila["total"] for fila in resumen["miembros_por_estado"]
    }
    assert miembros_estados[Miembro.Estado.APROBADA] == 1
    assert miembros_estados[Miembro.Estado.SOLICITADA] == 1
    assert miembros_estados[Miembro.Estado.RETIRADA] == 1
    assert dict(resumen["comunidades_por_provincia"]) == {
        "Imbabura": 1,
        "Loja": 1,
        "Sin provincia": 1,
    }
    nombres = {fila["comunidad"].nombre for fila in resumen["comunidades_tabla"]}
    assert nombres == {"Pendiente", "Publicada", "Sin dato"}
