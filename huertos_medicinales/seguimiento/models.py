import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from huertos_medicinales.aprendizaje.catalogo import PLANTAS


class Jardin(models.Model):
    class Tipo(models.TextChoices):
        PATIO = "patio", "Patio de casa"
        BALCON = "balcon", "Balcón"
        TERRENO = "terreno", "Terreno abierto"
        INTERIOR = "interior", "Dentro de casa"
        COLGADO = "colgado", "Colgado en la pared"
        PISO = "piso", "Terraza o piso"

    class Cerca(models.TextChoices):
        VIVA = "viva", "Cerca viva (plantas protectoras)"
        NATURAL = "natural", "Material natural (caña guadua, bahareque, tapial)"
        RECICLADO = "reciclado", "Material reciclado (tablas, botellas, neumáticos)"
        METALICA = "metalica", "Material metálico (alambre de púas)"
        CONVENCIONAL = (
            "convencional",
            "Material convencional (piedra, ladrillo, bloque)",
        )

    clima = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Localidad y entorno del jardín",
    )
    propietario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    nombre = models.CharField("Nombre del jardín", max_length=80)
    tipo = models.CharField(
        "Tipo de espacio",
        max_length=10,
        choices=Tipo,
        default=Tipo.PATIO,
    )
    tipo_cerca = models.CharField(
        "Cerca de seguridad",
        max_length=16,
        choices=Cerca,
        default=Cerca.VIVA,
        blank=True,
        help_text="Cómo protegen este espacio. Se refleja en el escenario ilustrado.",
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["creado", "pk"]

    def __str__(self):
        return self.nombre


class Practica(models.Model):
    class Estado(models.TextChoices):
        ACTIVA = "activa", "En seguimiento"
        FINALIZADA = "finalizada", "Finalizada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    participante = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    titulo = models.CharField("Nombre de la práctica", max_length=120)
    planta = models.CharField("Planta cultivada", max_length=100)
    inicio = models.DateField("Fecha de inicio")
    espacio = models.CharField(
        "Lugar de cultivo",
        max_length=160,
        help_text="Por ejemplo: maceta junto a la ventana. No incluyas tu dirección.",
    )
    objetivo = models.TextField("Qué quieres observar", max_length=1500)
    estado = models.CharField(max_length=16, choices=Estado, default=Estado.ACTIVA)
    dias_adelanto = models.PositiveIntegerField(
        "Días de adelanto (solo administración)",
        default=0,
        help_text=(
            "Uso exclusivo de administración para demostraciones. No cambia la "
            "fecha real de inicio ni las observaciones registradas."
        ),
    )
    jardin = models.ForeignKey(
        Jardin,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cultivos",
    )
    posicion = models.PositiveSmallIntegerField(null=True, blank=True)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["jardin", "posicion"],
                name="unique_garden_slot",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(jardin__isnull=True, posicion__isnull=True)
                    | models.Q(
                        jardin__isnull=False,
                        posicion__gte=1,
                        posicion__lte=6,
                        posicion__isnull=False,
                    )
                ),
                name="garden_slot_valid",
            ),
        ]
        ordering = ["-creada"]
        permissions = [
            (
                "avanzar_tiempo_practica",
                "Adelantar el tiempo de una práctica (demostraciones)",
            ),
        ]
        indexes = [models.Index(fields=["participante", "estado"])]

    def __str__(self):
        return self.titulo

    @property
    def info_planta(self):
        return next((item for item in PLANTAS if item["slug"] == self.planta), None)

    @property
    def imagen_jardin(self):
        if self.info_planta:
            return f"images/huertos/plantas/{self.planta}-sprite.png"
        return "images/huertos/maceta.svg"

    @property
    def imagen_referencia(self):
        if self.info_planta:
            return f"images/huertos/plantas/{self.planta}.png"
        return "images/huertos/maceta.svg"

    @property
    def planta_nombre(self):
        info = self.info_planta
        return info["nombre"] if info else self.planta

    @property
    def dias_transcurridos(self):
        return max(0, (timezone.localdate() - self.inicio).days) + self.dias_adelanto

    @property
    def etapa(self):
        info = self.info_planta
        if not info:
            return None
        dias = self.dias_transcurridos
        if dias < info["dias_germinacion"]:
            return "semilla"
        if dias < info["dias_madurez"]:
            return "creciendo"
        return "madura"


class Observacion(models.Model):
    practica = models.ForeignKey(
        Practica,
        on_delete=models.PROTECT,
        related_name="observaciones",
    )
    fecha = models.DateField("Fecha de la observación")
    accion = models.TextField("Qué hiciste", max_length=1500)
    resultado = models.TextField("Qué observaste", max_length=2000)
    pregunta = models.TextField("Dudas o dificultades", max_length=1000, blank=True)
    foto = models.ImageField(
        "Foto de la siembra",
        upload_to="seguimiento/fotos/%Y/%m/",
        blank=True,
        null=True,
        help_text="Opcional. Una foto que muestre el estado real de tu siembra.",
    )
    video_url = models.URLField(
        "Enlace a un video",
        blank=True,
        help_text=(
            "Opcional. Enlace a un video que muestre el crecimiento de tu siembra."
        ),
    )
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-creada"]

    def __str__(self):
        return f"{self.practica}: {self.fecha}"


class EventoPractica(models.Model):
    practica = models.ForeignKey(
        Practica,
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
        return f"{self.accion}: {self.practica_id}"


class ActividadCalendario(models.Model):
    # Categorias sugeridas. No son una lista cerrada: el campo `tipo` acepta
    # texto libre (HU-007) y estas claves solo activan el aviso lunar, los
    # colores y las estadisticas del calendario.
    TIPOS = [
        ("preparacion", "Preparación de la tierra"),
        ("siembra", "Siembra"),
        ("riego", "Riego"),
        ("deshierbe_aporque", "Deshierbe y aporque"),
        ("revision", "Revisión"),
        ("foto", "Fotografía"),
        ("poda", "Poda"),
        ("bano_planta", "Baño de la planta"),
        ("limpieza", "Limpieza"),
        ("cosecha", "Cosecha"),
        ("secado", "Secado"),
        ("empaquetado", "Empaquetado"),
        ("otro", "Otro cuidado"),
    ]

    ETIQUETAS_TIPO = dict(TIPOS)

    TECNICAS = [
        ("surcos", "Surcos"),
        ("andenes", "Andenes o terrazas"),
        ("camellones", "Camellones"),
    ]

    PROPAGACIONES = [
        ("semilla", "Semilla"),
        ("estaca", "Estaca"),
        ("esqueje", "Esqueje"),
        ("plantula", "Plántula"),
    ]

    PARTES = [
        ("hojas_flores_frutos", "Hojas, flores o frutos"),
        ("semillas_raices", "Semillas o raíces"),
    ]

    practica = models.ForeignKey(
        Practica,
        on_delete=models.PROTECT,
        related_name="actividades_calendario",
    )

    # Sin `choices` a proposito (INC-01): la interfaz permite escribir la
    # actividad libremente y sugiere las categorias de TIPOS.
    tipo = models.CharField("Actividad", max_length=60)

    fecha = models.DateField("Fecha")

    hora = models.TimeField("Hora", blank=True, null=True)

    tecnica = models.CharField(
        "Técnica de siembra",
        max_length=16,
        choices=TECNICAS,
        blank=True,
        help_text="Solo para siembra.",
    )

    propagacion = models.CharField(
        "Tipo de propagación",
        max_length=16,
        choices=PROPAGACIONES,
        blank=True,
        help_text="Solo para siembra.",
    )

    parte_usada = models.CharField(
        "Parte de la planta a cosechar",
        max_length=20,
        choices=PARTES,
        blank=True,
        help_text="Solo para cosecha.",
    )

    notas = models.TextField("Indicaciones", max_length=1500, blank=True)

    completada = models.BooleanField(default=False)

    completada_en = models.DateTimeField(null=True, blank=True)

    RECORDATORIOS = [
        (0, "El mismo día"),
        (1, "1 día antes"),
        (2, "2 días antes"),
        (3, "3 días antes"),
        (7, "1 semana antes"),
    ]

    recordatorio_dias_antes = models.PositiveSmallIntegerField(
        "Avisarme",
        choices=RECORDATORIOS,
        null=True,
        blank=True,
        default=1,
        help_text=(
            "Cuándo quieres verla en tus notificaciones. Déjalo vacío "
            "para no recibir aviso."
        ),
    )

    class Meta:
        ordering = ["fecha", "hora", "pk"]

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.practica} · {self.fecha}"

    def get_tipo_display(self):
        """Etiqueta de la categoria conocida o, si es texto libre, el texto tal cual."""
        return self.ETIQUETAS_TIPO.get(self.tipo, self.tipo)

    @property
    def tipo_categoria(self):
        """Clave CSS segura: la categoria conocida o "otro" para texto libre."""
        return self.tipo if self.tipo in self.ETIQUETAS_TIPO else "otro"


class Empaquetado(models.Model):
    class Region(models.TextChoices):
        SIERRA = "sierra", "Sierra"
        COSTA = "costa", "Costa"
        AMAZONIA = "amazonia", "Amazonía"

    DIAS_CADUCIDAD = {Region.SIERRA: 365, Region.COSTA: 180, Region.AMAZONIA: 180}

    practica = models.ForeignKey(
        Practica,
        on_delete=models.PROTECT,
        related_name="empaquetados",
    )
    peso_gramos = models.PositiveIntegerField(
        "Peso del contenido (gramos)",
        default=100,
        help_text="El empacado tradicional es de 100 gramos por unidad.",
    )
    indicaciones = models.TextField("Indicaciones de uso", max_length=1000)
    dosificacion = models.CharField("Dosificación", max_length=200)
    contraindicaciones = models.TextField(
        "Contraindicaciones",
        max_length=1000,
        blank=True,
    )
    region = models.CharField(
        "Región de almacenaje",
        max_length=10,
        choices=Region,
        default=Region.SIERRA,
    )
    fecha_empaquetado = models.DateField("Fecha de empaquetado")
    fecha_caducidad = models.DateField("Fecha de caducidad", editable=False)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_empaquetado", "-pk"]

    def __str__(self):
        return f"Empaquetado: {self.practica} · {self.fecha_empaquetado}"

    def save(self, *args, **kwargs):

        self.fecha_caducidad = self.fecha_empaquetado + timedelta(
            days=self.DIAS_CADUCIDAD[self.region],
        )
        super().save(*args, **kwargs)
