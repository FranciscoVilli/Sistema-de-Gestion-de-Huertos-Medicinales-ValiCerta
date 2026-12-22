import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.db import IntegrityError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from huertos_medicinales.aprendizaje.educational_models import CompetenciaAdquirida
from huertos_medicinales.aprendizaje.educational_models import IntentoCapitulo
from huertos_medicinales.aprendizaje.educational_models import RutaEducativa
from huertos_medicinales.panel.gardens import plantas_desbloqueadas
from huertos_medicinales.seguimiento.models import Jardin
from huertos_medicinales.seguimiento.models import Practica

pytestmark = pytest.mark.django_db


def unlock(user, species):

    call_command("seed_plant_routes", verbosity=0)
    route = RutaEducativa.objects.filter(
        especie=species,
        estado__in=["piloto", "publicado"],
    ).first()
    if route is None:
        route = RutaEducativa.objects.create(
            slug="test-" + species,
            nombre=species,
            especie=species,
            estado="publicado",
        )
    for competency in route.requisitos.all():
        exam = competency.evaluacioneducativa_set.first()
        attempt = IntentoCapitulo.objects.create(
            user=user,
            evaluacion=exam,
            version="test",
            contenido={},
            aprobado=True,
            finalizado=timezone.now(),
        )
        CompetenciaAdquirida.objects.get_or_create(
            user=user,
            competencia=competency,
            defaults={"intento": attempt},
        )


@pytest.fixture
def setup(client, django_user_model):
    u = django_user_model.objects.create_user(email="garden-test@example.com")
    other = django_user_model.objects.create_user(email="other-garden@example.com")
    client.force_login(u)
    g = Jardin.objects.create(propietario=u, nombre="Mi balcón")
    foreign = Jardin.objects.create(propietario=other, nombre="Privado")
    p = Practica.objects.create(
        participante=u,
        titulo="Menta de prueba",
        planta="menta",
        inicio=timezone.localdate(),
        espacio="Ventana",
        objetivo="Observar",
    )
    return u, other, g, foreign, p


def test_empty_garden_and_creation(client, setup):
    u, _other, g, _foreign, _p = setup
    response = client.get(reverse("workspace"), {"jardin": g.pk})
    assert response.status_code == 200
    assert response.context["libres"] == 6
    assert response.context["seleccionada"] is None
    assert response.content.count(b"empty-ring") == 6
    # A new garden can be created at any time, even while an existing one
    # (here still completely empty) has free spaces of its own.
    response = client.post(
        reverse("garden_new"),
        {"nombre": "Segundo jardín", "tipo": "balcon"},
    )
    assert response.status_code == 302
    assert Jardin.objects.filter(propietario=u).count() == 2
    segundo = Jardin.objects.get(propietario=u, nombre="Segundo jardín")
    assert response.url == reverse("workspace") + f"?jardin={segundo.pk}"
    for posicion in range(1, 7):
        Practica.objects.create(
            participante=u,
            jardin=g,
            posicion=posicion,
            titulo=f"Cultivo {posicion}",
            planta="menta",
            inicio=timezone.localdate(),
            espacio="Ventana",
            objetivo="Observar",
        )
    response = client.post(
        reverse("garden_new"),
        {"nombre": "Tercer jardín", "tipo": "terreno"},
    )
    assert response.status_code == 302
    assert Jardin.objects.filter(propietario=u).count() == 3


def test_garden_type_selection_sets_scene(client, django_user_model):
    u = django_user_model.objects.create_user(email="scene-test@example.com")
    client.force_login(u)
    response = client.post(
        reverse("garden_new"),
        {"nombre": "Mi colgado", "tipo": "colgado"},
    )
    assert response.status_code == 302
    nuevo = Jardin.objects.get(propietario=u, nombre="Mi colgado")
    assert nuevo.tipo == "colgado"
    response = client.get(reverse("workspace"), {"jardin": nuevo.pk})
    assert "escena-colgado" in response.content.decode()
    assert response.content.count(b"jardin-colgado.png") == 1


def test_garden_creation_requires_a_type(client, django_user_model):
    u = django_user_model.objects.create_user(email="no-scene-test@example.com")
    client.force_login(u)
    assert (
        client.post(
            reverse("garden_new"),
            {"nombre": "Sin tipo elegido"},
        ).status_code
        == 200
    )
    assert Jardin.objects.filter(propietario=u, nombre="Sin tipo elegido").count() == 0


def test_garden_fence_selection_sets_scene_outline(client, django_user_model):
    u = django_user_model.objects.create_user(email="fence-test@example.com")
    client.force_login(u)
    response = client.post(
        reverse("garden_new"),
        {"nombre": "Mi huerto cercado", "tipo": "terreno", "tipo_cerca": "metalica"},
    )
    assert response.status_code == 302
    nuevo = Jardin.objects.get(propietario=u, nombre="Mi huerto cercado")
    assert nuevo.tipo_cerca == "metalica"
    response = client.get(reverse("workspace"), {"jardin": nuevo.pk})
    content = response.content.decode()
    assert "cerca-metalica" in content
    assert "Cerca: Material metálico (alambre de púas)" in content


def test_garden_without_fence_choice_defaults_to_viva_outline(
    client,
    django_user_model,
):
    u = django_user_model.objects.create_user(email="no-fence-test@example.com")
    client.force_login(u)
    client.post(reverse("garden_new"), {"nombre": "Sin cerca elegida", "tipo": "patio"})
    nuevo = Jardin.objects.get(propietario=u, nombre="Sin cerca elegida")
    response = client.get(reverse("workspace"), {"jardin": nuevo.pk})
    assert "cerca-viva" in response.content.decode()


def test_place_move_release_preserves_crop(client, setup):
    u, _other, g, _foreign, p = setup
    unlock(u, "menta")
    url = reverse("garden_place", args=[g.pk, 2])
    assert client.post(url, {"modo": "existente", "cultivo": p.pk}).status_code == 302
    p.refresh_from_db()
    assert (p.jardin_id, p.posicion) == (g.pk, 2)
    response = client.get(reverse("workspace"), {"jardin": g.pk, "cultivo": p.pk})
    assert response.status_code == 200
    assert response.context["libres"] == 5
    assert response.context["seleccionada"].pk == p.pk
    second = Jardin.objects.create(propietario=u, nombre="Patio")
    assert (
        client.post(
            reverse("garden_place", args=[second.pk, 4]),
            {"modo": "existente", "cultivo": p.pk},
        ).status_code
        == 302
    )
    p.refresh_from_db()
    assert p.jardin_id == second.pk
    assert p.posicion == 4
    assert not g.cultivos.exists()
    assert client.post(reverse("garden_release", args=[p.pk])).status_code == 302
    p.refresh_from_db()
    assert p.jardin_id is None
    assert p.posicion is None
    assert p.espacio == "Ventana"
    assert p.eventos.count() == 3


def test_ownership_and_free_real_cultivation(client, setup):
    u, other, g, foreign, p = setup
    assert client.get(reverse("workspace"), {"jardin": foreign.pk}).status_code == 404
    assert (
        client.post(
            reverse("garden_place", args=[foreign.pk, 1]),
            {"modo": "existente", "cultivo": p.pk},
        ).status_code
        == 404
    )
    outsider = Practica.objects.create(
        participante=other,
        titulo="Privado",
        planta="menta",
        inicio=timezone.localdate(),
        espacio="Privado",
        objetivo="Privado",
    )
    assert (
        client.post(
            reverse("garden_place", args=[g.pk, 1]),
            {"modo": "existente", "cultivo": outsider.pk},
        ).status_code
        == 404
    )
    assert client.post(reverse("garden_release", args=[outsider.pk])).status_code == 404
    response = client.post(
        reverse("garden_place", args=[g.pk, 1]),
        {
            "modo": "nueva",
            "titulo": "Bloqueada",
            "planta": "menta",
            "inicio": timezone.localdate(),
            "espacio": "Patio",
            "objetivo": "Observar",
        },
    )
    assert response.status_code == 200
    assert not g.cultivos.filter(participante=u, planta="menta").exists()
    assert client.get(reverse("garden_place", args=[g.pk, 7])).status_code == 404


def test_full_garden_and_constraints(client, setup):
    u, _other, g, _foreign, p = setup
    for i in range(1, 7):
        Practica.objects.create(
            participante=u,
            titulo=f"Planta {i}",
            planta="menta",
            inicio=timezone.localdate(),
            espacio="Patio",
            objetivo="Observar",
            jardin=g,
            posicion=i,
        )
    response = client.get(reverse("workspace"), {"jardin": g.pk})
    assert response.context["libres"] == 0
    assert "Jardín lleno" in response.content.decode()
    assert (
        client.post(
            reverse("garden_place", args=[g.pk, 1]),
            {"modo": "existente", "cultivo": p.pk},
        ).status_code
        == 200
    )
    p.refresh_from_db()
    assert p.jardin_id is None
    p.jardin = g
    p.posicion = 1
    with pytest.raises(IntegrityError), transaction.atomic():
        p.save()
    p.posicion = 7
    with pytest.raises(IntegrityError), transaction.atomic():
        p.save()


def test_new_unlocked_crop_and_post_only_release(client, setup):
    u, _other, g, _foreign, _p = setup
    unlock(u, "manzanilla")
    response = client.post(
        reverse("garden_place", args=[g.pk, 3]),
        {"modo": "seleccionar", "planta": "manzanilla"},
    )
    assert response.status_code == 302
    created = g.cultivos.get(posicion=3)
    assert created.participante_id == u.pk
    assert created.planta == "manzanilla"
    assert client.get(reverse("garden_release", args=[created.pk])).status_code == 405
    assert (
        client.get(
            reverse("workspace"),
            {"jardin": g.pk, "cultivo": created.pk},
        ).status_code
        == 200
    )


def test_visual_selector_checks_learning_and_occupied_slot(client, setup):
    u, _other, g, _foreign, _p = setup
    url = reverse("garden_place", args=[g.pk, 1])
    assert "Continuar aprendiendo" in client.get(url).content.decode()
    assert (
        client.post(url, {"modo": "seleccionar", "planta": "manzanilla"}).status_code
        == 200
    )
    assert not g.cultivos.exists()
    unlock(u, "manzanilla")
    response = client.get(url)
    assert [item["slug"] for item in response.context["plantas_disponibles"]] == [
        "manzanilla",
    ]
    assert 'name="titulo"' not in response.content.decode()
    assert (
        client.post(url, {"modo": "seleccionar", "planta": "menta"}).status_code == 200
    )
    assert not g.cultivos.exists()
    assert (
        client.post(
            url,
            {"modo": "seleccionar", "planta": "manzanilla", "inicio": "2000-01-01"},
        ).status_code
        == 302
    )
    crop = g.cultivos.get()
    assert crop.inicio == timezone.localdate()
    assert crop.participante == u
    assert (
        client.post(url, {"modo": "seleccionar", "planta": "manzanilla"}).status_code
        == 200
    )
    assert g.cultivos.count() == 1


def test_route_without_requirements_does_not_unlock(client, setup):

    _u, _other, g, _foreign, _p = setup
    RutaEducativa.objects.create(
        slug="empty",
        nombre="Menta",
        especie="menta",
        estado="publicado",
    )
    response = client.get(reverse("garden_place", args=[g.pk, 1]))
    assert not response.context["plantas_disponibles"]


def test_demo_access_is_explicit_and_does_not_unlock_other_accounts(client, setup):

    u, other, _g, _foreign, _p = setup
    group = Group.objects.create(name="Huertos · Demostración de aprendizaje completo")
    u.groups.add(group)
    assert len(plantas_desbloqueadas(u)) == 4
    assert plantas_desbloqueadas(other) == []
    u.groups.remove(group)
    assert plantas_desbloqueadas(u) == []
