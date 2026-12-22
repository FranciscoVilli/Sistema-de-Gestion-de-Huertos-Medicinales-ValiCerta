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


@pytest.fixture
def msp(django_user_model):
    user = django_user_model.objects.create_user(email="msp@example.com")
    grupo = Group.objects.create(name="MSP")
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
    assert "Mis comunidades" in content
    client.force_login(ministerio)
    content = client.get(reverse("comunidades:auditoria")).content.decode()
    assert "Auditoría" in content
    assert "Mis comunidades" not in content


@pytest.mark.parametrize(
    "nombre_url",
    ["workspace", "learning", "calendar", "comunidades:listado", "comunidades:ranking"],
)
def test_ministerio_is_redirected_away_from_the_rest_of_the_app(
    client,
    ministerio,
    nombre_url,
):
    client.force_login(ministerio)
    response = client.get(reverse(nombre_url))
    assert response.status_code == 302
    assert response.url == reverse("comunidades:auditoria")


def test_ministerio_can_still_reach_auditoria_and_log_out(client, ministerio):
    client.force_login(ministerio)
    assert client.get(reverse("comunidades:auditoria")).status_code == 200
    assert client.post(reverse("account_logout")).status_code in (200, 302)


def test_home_sends_ministerio_straight_to_auditoria(client, ministerio):
    client.force_login(ministerio)
    response = client.get(reverse("home"))
    assert response.status_code == 302
    assert response.url == reverse("comunidades:auditoria")


def test_home_sends_other_users_to_workspace(client, django_user_model):
    user = django_user_model.objects.create_user(email="normal@example.com")
    client.force_login(user)
    response = client.get(reverse("home"))
    assert response.status_code == 302
    assert response.url == reverse("workspace")


def test_validacion_msp_requires_msp_group(client, django_user_model):
    assert client.get(reverse("comunidades:validacion_msp")).status_code == 302
    ajeno = django_user_model.objects.create_user(email="ajeno2@example.com")
    client.force_login(ajeno)
    response = client.get(reverse("comunidades:validacion_msp"))
    assert response.status_code == 302
    assert response.url == reverse("comunidades:listado")


def test_validacion_msp_accessible_to_msp(client, msp):
    client.force_login(msp)
    assert client.get(reverse("comunidades:validacion_msp")).status_code == 200


def test_home_sends_msp_straight_to_validacion(client, msp):
    client.force_login(msp)
    response = client.get(reverse("home"))
    assert response.status_code == 302
    assert response.url == reverse("comunidades:validacion_msp")


@pytest.mark.parametrize(
    "nombre_url",
    ["workspace", "learning", "calendar", "comunidades:listado", "comunidades:ranking"],
)
def test_msp_is_redirected_away_from_the_rest_of_the_app(client, msp, nombre_url):
    client.force_login(msp)
    response = client.get(reverse(nombre_url))
    assert response.status_code == 302
    assert response.url == reverse("comunidades:validacion_msp")


def test_msp_can_still_reach_validacion_and_log_out(client, msp):
    client.force_login(msp)
    assert client.get(reverse("comunidades:validacion_msp")).status_code == 200
    assert client.post(reverse("account_logout")).status_code in (200, 302)


def test_msp_guarda_validacion_de_una_comunidad(client, msp, django_user_model):
    com = comunidad(django_user_model, nombre="Huerto de prueba")
    client.force_login(msp)
    response = client.post(
        reverse("comunidades:validacion_msp_form", args=[com.pk]),
        {
            "informacion_veraz": "on",
            "responsable_identificable": "on",
            "actividades_evidenciadas": "on",
            "condiciones_adecuadas": "on",
            "fecha_visita": "2026-12-20",
            "observaciones": "Todo en orden.",
        },
    )
    assert response.status_code == 302
    validacion = com.validacion_msp
    assert validacion.cumple
    assert validacion.revisor == msp


def test_msp_guarda_validacion_que_no_cumple(client, msp, django_user_model):
    com = comunidad(django_user_model, nombre="Huerto incompleto")
    client.force_login(msp)
    client.post(
        reverse("comunidades:validacion_msp_form", args=[com.pk]),
        {
            "informacion_veraz": "on",
            "fecha_visita": "2026-12-20",
        },
    )
    assert not com.validacion_msp.cumple


def test_notificaciones_ocultas_para_roles_externos(client, ministerio, msp):
    for user, destino in [
        (ministerio, "comunidades:auditoria"),
        (msp, "comunidades:validacion_msp"),
    ]:
        client.force_login(user)
        content = client.get(reverse(destino)).content.decode()
        assert 'class="notif-menu"' not in content
        client.logout()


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
