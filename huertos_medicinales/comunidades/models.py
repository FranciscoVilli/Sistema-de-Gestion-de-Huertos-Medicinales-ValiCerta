import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.core.validators import MinValueValidator
from django.db import models

from huertos_medicinales.aprendizaje.catalogo import PLANTAS

from .media_storage import attachment_path
from .media_storage import forum_storage


class Comunidad(models.Model):
    grupo_virtual = models.BooleanField(default=False)

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente de revisión"
        PUBLICADA = "publicada", "Publicada"
        RETIRADA = "retirada", "Retirada de publicación"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    responsable = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    nombre = models.CharField("Nombre de la comunidad o huerto", max_length=140)
    provincia = models.CharField("Provincia", max_length=80)
    localidad = models.CharField("Cantón o localidad", max_length=100)
    descripcion = models.TextField("Presentación de la comunidad", max_length=2000)
    encuentro = models.TextField(
        "Cómo participar o conocer los encuentros",
        max_length=1000,
        help_text=(
            "Describe un canal público o un punto comunitario. No "
            "incluyas domicilios ni datos personales de terceros."
        ),
    )
    plantas_destacadas = models.CharField(
        "Plantas que cultiva esta comunidad",
        max_length=200,
        blank=True,
        help_text=(
            "Opcional. Nombres separados por coma, por ejemplo: manzanilla, menta."
        ),
    )
    latitud = models.DecimalField(
        "Latitud aproximada",
        null=True,
        blank=True,
        max_digits=4,
        decimal_places=2,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitud = models.DecimalField(
        "Longitud aproximada",
        null=True,
        blank=True,
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    estado = models.CharField(
        max_length=16,
        choices=Estado,
        default=Estado.PENDIENTE,
        db_index=True,
    )
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nombre"]
        permissions = [
            ("publicar_comunidad", "Revisar y publicar comunidades en el mapa"),
        ]

    def __str__(self):
        return self.nombre

    @property
    def puntos(self):
        return sum(m.puntos for m in self.miembros.filter(estado="aprobada"))


class HuertoReal(models.Model):
    class Diseno(models.TextChoices):
        EN_TIERRA = "en_tierra", "En tierra (surcos, camadas, camellones o terrazas)"
        VERTICAL = "vertical", "Vertical (paredes)"
        COLGANTE = "colgante", "Colgante (techos)"
        PISO = "piso", "En piso (maceteros, botellas, llantas)"

    class Cerca(models.TextChoices):
        VIVA = "viva", "Cerca viva (plantas protectoras)"
        NATURAL = "natural", "Material natural (caña guadua, bahareque, tapial)"
        RECICLADO = "reciclado", "Material reciclado (tablas, botellas, neumáticos)"
        METALICA = "metalica", "Material metálico (alambre de púas)"
        CONVENCIONAL = (
            "convencional",
            "Material convencional (piedra, ladrillo, bloque)",
        )

    class Suelo(models.TextChoices):
        ARCILLOSO = "arcilloso", "Arcilloso"
        LIMOSO = "limoso", "Limoso"
        ARENOSO = "arenoso", "Arenoso"
        MARGOSO = "margoso", "Margoso"
        GREDOSO = "gredoso", "Gredoso"
        PANTANOSO = "pantanoso", "Pantanoso"

    class AguaRiego(models.TextChoices):
        RIO = "rio", "Río"
        CANAL = "canal", "Canal de riego"
        GOTEO = "goteo", "Riego por goteo"
        OTRO = "otro", "Otro"

    class Abono(models.TextChoices):
        BARBECHO = "barbecho", "Barbecho"
        RESTOS_VEGETALES = "restos_vegetales", "Restos vegetales"
        HOJA = "hoja", "Hoja"
        COMPOST = "compost", "Compost"
        OTRO = "otro", "Otro"

    class UnidadArea(models.TextChoices):
        M2 = "m2", "metros cuadrados"
        HA = "ha", "hectáreas"

    comunidad = models.OneToOneField(
        Comunidad,
        on_delete=models.CASCADE,
        related_name="huerto_real",
    )
    provincia = models.CharField("Provincia", max_length=80)
    parroquia = models.CharField("Parroquia", max_length=100)
    plantas = models.JSONField(
        "Plantas medicinales que cultivan",
        default=list,
        blank=True,
        help_text=(
            "Según las plantas elegidas se recomienda el suelo, el agua "
            "de riego y el abono."
        ),
    )
    tipo_diseno = models.CharField("Diseño del huerto", max_length=16, choices=Diseno)
    tecnica_diseno = models.CharField(
        "Técnica específica",
        max_length=120,
        blank=True,
        help_text="Por ejemplo: surcos, maceteros colgantes, botellas recicladas.",
    )
    tipo_cerca = models.CharField("Cerca de seguridad", max_length=16, choices=Cerca)
    detalle_cerca = models.CharField(
        "Detalle de la cerca",
        max_length=150,
        blank=True,
        help_text="Por ejemplo: higuerilla, floripondio, caña guadua.",
    )
    area_total = models.DecimalField("Área total", max_digits=8, decimal_places=2)
    unidad_area = models.CharField(
        max_length=4,
        choices=UnidadArea,
        default=UnidadArea.M2,
    )
    tipo_suelo = models.CharField(
        "Tipo de suelo",
        max_length=16,
        choices=Suelo,
        blank=True,
        help_text="Recomendado automáticamente según las plantas elegidas.",
    )
    tipo_agua_riego = models.CharField(
        "Agua de riego",
        max_length=16,
        choices=AguaRiego,
        blank=True,
        help_text="Recomendado automáticamente según las plantas elegidas.",
    )
    detalle_riego = models.CharField("Detalle del riego", max_length=150, blank=True)
    tipo_abono = models.CharField(
        "Abono natural",
        max_length=20,
        choices=Abono,
        blank=True,
        help_text="Recomendado automáticamente según las plantas elegidas.",
    )
    detalle_abono = models.CharField("Detalle del abono", max_length=150, blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Huerto real: {self.comunidad}"

    @property
    def plantas_nombres(self):

        nombres = {planta["slug"]: planta["nombre"] for planta in PLANTAS}
        return [nombres[slug] for slug in self.plantas if slug in nombres]


class Bodega(models.Model):
    huerto_real = models.OneToOneField(
        HuertoReal,
        on_delete=models.CASCADE,
        related_name="bodega",
    )
    tiene_espacio_herramientas = models.BooleanField(
        "Espacio para herramientas e implementos",
        default=False,
    )
    detalle_herramientas = models.CharField(max_length=150, blank=True)
    tiene_espacio_semillas = models.BooleanField(
        "Espacio para semillas, estacas, esquejes o plántulas",
        default=False,
    )
    detalle_semillas = models.CharField(max_length=150, blank=True)
    tiene_espacio_abonos = models.BooleanField(
        "Espacio para abonos orgánicos y compost",
        default=False,
    )
    detalle_abonos = models.CharField(max_length=150, blank=True)

    def __str__(self):
        return f"Bodega: {self.huerto_real.comunidad}"


class ValidacionMSP(models.Model):
    """Checklist que llena el personal del Ministerio de Salud Pública tras
    visitar presencialmente la comunidad. No reemplaza la visita: solo
    registra su resultado."""

    comunidad = models.OneToOneField(
        Comunidad,
        on_delete=models.CASCADE,
        related_name="validacion_msp",
    )
    informacion_veraz = models.BooleanField(
        "La información registrada del huerto es veraz",
        default=False,
    )
    responsable_identificable = models.BooleanField(
        "El responsable es identificable y contactable",
        default=False,
    )
    actividades_evidenciadas = models.BooleanField(
        "Las actividades registradas cuentan con evidencia real",
        default=False,
    )
    condiciones_adecuadas = models.BooleanField(
        "El huerto cumple con condiciones adecuadas de cultivo",
        default=False,
    )
    observaciones = models.TextField(
        "Observaciones de la visita",
        max_length=1000,
        blank=True,
    )
    fecha_visita = models.DateField("Fecha de la visita")
    revisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="validaciones_msp",
    )
    actualizada = models.DateTimeField(auto_now=True)

    def __str__(self):
        estado = "Cumple" if self.cumple else "No cumple"
        return f"Validación MSP: {self.comunidad} ({estado})"

    @property
    def cumple(self):
        return all(
            [
                self.informacion_veraz,
                self.responsable_identificable,
                self.actividades_evidenciadas,
                self.condiciones_adecuadas,
            ],
        )


class Miembro(models.Model):
    class Estado(models.TextChoices):
        SOLICITADA = "solicitada", "Solicitud enviada"
        APROBADA = "aprobada", "Miembro aprobado"
        RETIRADA = "retirada", "Retirado de la comunidad"

    class Genero(models.TextChoices):
        FEMENINO = "femenino", "Femenino"
        MASCULINO = "masculino", "Masculino"
        OTRO = "otro", "Otro"
        PREFIERE_NO_DECIR = "prefiere_no_decir", "Prefiere no decir"

    class Nivel(models.TextChoices):
        APRENDIZ = "aprendiz", "Aprendiz"
        OFICIAL = "oficial", "Oficial"
        MAESTRO = "maestro", "Maestro"

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="membresia",
    )
    comunidad = models.ForeignKey(
        Comunidad,
        on_delete=models.PROTECT,
        related_name="miembros",
    )
    fecha_nacimiento = models.DateField("Fecha de nacimiento")
    genero = models.CharField("Género", max_length=20, choices=Genero, blank=True)
    estado = models.CharField(
        max_length=16,
        choices=Estado,
        default=Estado.SOLICITADA,
        db_index=True,
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["comunidad_id", "usuario_id"]

    def __str__(self):
        return f"{self.usuario}: {self.comunidad}"

    @property
    def puntos(self):
        from . import gamificacion  # noqa: PLC0415 (evita una importación circular)

        return gamificacion.calcular_puntos(self)

    @property
    def nivel(self):
        from . import gamificacion  # noqa: PLC0415 (evita una importación circular)

        puntos = self.puntos
        if puntos >= gamificacion.UMBRAL_MAESTRO:
            return self.Nivel.MAESTRO
        if puntos >= gamificacion.UMBRAL_OFICIAL:
            return self.Nivel.OFICIAL
        return self.Nivel.APRENDIZ

    @property
    def insignias(self):
        return self.insignias_obtenidas.all()


class InsigniaObtenida(models.Model):
    miembro = models.ForeignKey(
        Miembro,
        on_delete=models.CASCADE,
        related_name="insignias_obtenidas",
    )
    clave = models.CharField(max_length=40)
    obtenida = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["miembro", "clave"],
                name="unique_member_badge",
            ),
        ]
        ordering = ["-obtenida"]

    def __str__(self):
        return f"{self.clave}: {self.miembro}"

    @property
    def info(self):
        from .gamificacion import INSIGNIAS  # noqa: PLC0415 (evita una importación circular)

        return next((i for i in INSIGNIAS if i["clave"] == self.clave), None)


class Mision(models.Model):
    titulo = models.CharField("Título del reto", max_length=120)
    descripcion = models.TextField("Descripción", max_length=500)
    meta_actividades = models.PositiveSmallIntegerField(
        "Actividades a completar en el período",
    )
    puntos_recompensa = models.PositiveSmallIntegerField("Puntos de recompensa")
    fecha_inicio = models.DateField("Fecha de inicio")
    fecha_fin = models.DateField("Fecha de cierre")
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["-fecha_inicio"]

    def __str__(self):
        return self.titulo


class CertificacionTalento(models.Model):
    class Estado(models.TextChoices):
        PROPUESTA = "propuesta", "Propuesta por la comunidad"
        CERTIFICADA = "certificada", "Certificada"
        RECHAZADA = "rechazada", "Rechazada"

    miembro = models.ForeignKey(
        Miembro,
        on_delete=models.CASCADE,
        related_name="talentos",
    )
    talento = models.CharField("Talento", max_length=80)
    estado = models.CharField(
        max_length=16,
        choices=Estado,
        default=Estado.PROPUESTA,
        db_index=True,
    )
    propuesto_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="talentos_propuestos",
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["miembro", "talento"],
                condition=models.Q(estado__in=["propuesta", "certificada"]),
                name="unique_active_member_talent",
            ),
        ]
        ordering = ["-creado"]
        permissions = [
            ("certificar_talento", "Certificar o rechazar talentos propuestos"),
        ]

    def __str__(self):
        return f"{self.talento}: {self.miembro}"


class EventoComunidad(models.Model):
    comunidad = models.ForeignKey(
        Comunidad,
        on_delete=models.PROTECT,
        related_name="eventos",
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    accion = models.CharField(max_length=40)
    detalle = models.JSONField(default=dict)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]

    def __str__(self):
        return f"{self.accion}: {self.comunidad_id}"


class PerfilComunitario(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil_comunitario",
    )
    nombre = models.CharField("Nombre público", max_length=80)
    nivel = models.CharField(
        "Experiencia declarada",
        max_length=16,
        blank=True,
        choices=[
            ("inicial", "Principiante"),
            ("intermedio", "Intermedio"),
            ("avanzado", "Avanzado"),
        ],
    )
    experiencia = models.TextField("Sobre tu experiencia", max_length=1000, blank=True)
    anos = models.PositiveSmallIntegerField(
        "Años cultivando (opcional)",
        null=True,
        blank=True,
        validators=[MaxValueValidator(100)],
    )
    localidad = models.CharField("Ciudad o sector general", max_length=120, blank=True)
    visible = models.BooleanField("Mostrar mi perfil a la comunidad", default=False)

    def __str__(self):
        return self.nombre


class JardinCompartido(models.Model):
    jardin = models.OneToOneField(
        "seguimiento.Jardin",
        on_delete=models.CASCADE,
        related_name="publicacion",
    )
    visible = models.BooleanField(
        "Autorizo publicar este jardín y su ubicación aproximada",
        default=False,
    )
    localidad = models.CharField("Ciudad o sector (sin dirección)", max_length=120)
    latitud = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitud = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    actualizada = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.localidad} · jardín {self.jardin_id}"


class Pregunta(models.Model):
    foto = models.ImageField(
        upload_to=attachment_path,
        storage=forum_storage,
        blank=True,
    )
    video = models.FileField(
        upload_to=attachment_path,
        storage=forum_storage,
        blank=True,
    )
    enlace = models.URLField(blank=True, max_length=600)
    encuesta = models.JSONField(default=list, blank=True)

    TIPOS = [
        ("pregunta", "Pregunta"),
        ("experiencia", "Experiencia"),
        ("consejo", "Consejo"),
    ]
    tipo = models.CharField(
        "Tipo de publicación",
        max_length=12,
        choices=TIPOS,
        default="pregunta",
    )
    guardada_por = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="publicaciones_guardadas",
    )
    reportada_por = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="publicaciones_reportadas",
    )
    comunidad = models.ForeignKey(
        Comunidad,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="temas",
    )
    visibilidad = models.CharField(
        "Visibilidad",
        max_length=8,
        choices=[
            ("publico", "Público: cualquiera puede leer"),
            ("privado", "Privado: solo integrantes de la comunidad"),
        ],
        default="publico",
    )
    CATEGORIAS = [
        ("cultivo", "Cultivo"),
        ("plagas", "Plagas y enfermedades"),
        ("riego", "Riego"),
        ("suelo", "Suelo y nutrientes"),
        ("experiencias", "Experiencias"),
        ("cosecha", "Cosecha"),
    ]
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="preguntas_comunidad",
    )
    titulo = models.CharField("Título de tu pregunta", max_length=180)
    contenido = models.TextField("Describe tu pregunta o experiencia", max_length=5000)
    categoria = models.CharField(
        "Categoría",
        max_length=20,
        choices=CATEGORIAS,
        blank=True,
    )
    resuelta = models.BooleanField(default=False)
    oculta = models.BooleanField(default=False)
    huella = models.CharField(max_length=64, editable=False)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-creada", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(visibilidad="publico")
                | models.Q(comunidad__isnull=False),
                name="private_topic_has_community",
            ),
            models.UniqueConstraint(
                fields=["autor", "huella"],
                condition=models.Q(oculta=False),
                name="community_unique_question",
            ),
        ]
        indexes = [models.Index(fields=["oculta", "categoria", "-creada"])]

    def __str__(self):
        return self.titulo


class Respuesta(models.Model):
    padre = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="hijos",
    )
    raiz = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="descendientes",
    )
    profundidad = models.PositiveSmallIntegerField(default=0)
    pregunta = models.ForeignKey(
        Pregunta,
        on_delete=models.CASCADE,
        related_name="respuestas",
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="respuestas_comunidad",
    )
    contenido = models.TextField("Tu respuesta", max_length=4000)
    huella = models.CharField(max_length=64, editable=False)
    oculta = models.BooleanField(default=False)
    reportada_por = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="respuestas_reportadas",
    )
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["creada", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["pregunta", "autor", "huella"],
                condition=models.Q(oculta=False),
                name="community_unique_answer",
            ),
        ]

    def __str__(self):
        return f"Respuesta {self.pk} a la pregunta {self.pregunta_id}"


class VotoPregunta(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    pregunta = models.ForeignKey(
        Pregunta,
        on_delete=models.CASCADE,
        related_name="votos",
    )
    valor = models.SmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "pregunta"],
                name="unique_topic_vote",
            ),
            models.CheckConstraint(
                condition=models.Q(valor__in=[-1, 1]),
                name="valid_topic_vote",
            ),
        ]

    def __str__(self):
        return f"Voto {self.valor:+d} de {self.usuario_id} en {self.pregunta_id}"


class VotoRespuesta(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    respuesta = models.ForeignKey(
        Respuesta,
        on_delete=models.CASCADE,
        related_name="votos",
    )
    valor = models.SmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "respuesta"],
                name="unique_reply_vote",
            ),
            models.CheckConstraint(
                condition=models.Q(valor__in=[-1, 1]),
                name="valid_reply_vote",
            ),
        ]

    def __str__(self):
        return f"Voto {self.valor:+d} de {self.usuario_id} en {self.respuesta_id}"


class VotoEncuesta(models.Model):
    pregunta = models.ForeignKey(
        Pregunta,
        on_delete=models.CASCADE,
        related_name="votos_encuesta",
    )
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    opcion = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["pregunta", "usuario"],
                name="one_poll_vote_per_user",
            ),
        ]

    def __str__(self):
        return f"Opción {self.opcion} de {self.usuario_id} en {self.pregunta_id}"
