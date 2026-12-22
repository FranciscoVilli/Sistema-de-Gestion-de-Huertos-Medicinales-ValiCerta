from allauth.account.forms import SignupForm
from allauth.socialaccount.forms import SignupForm as SocialSignupForm
from django import forms
from django.contrib.auth import forms as admin_forms
from django.db import transaction
from django.forms import EmailField
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from huertos_medicinales.privacidad.models import AceptacionCondiciones
from huertos_medicinales.privacidad.models import AceptacionReglasForo
from huertos_medicinales.privacidad.preferences import VERSION

from .models import User


class UserAdminChangeForm(admin_forms.UserChangeForm):
    class Meta(admin_forms.UserChangeForm.Meta):
        model = User
        field_classes = {"email": EmailField}


class UserAdminCreationForm(admin_forms.AdminUserCreationForm):
    """
    Form for User Creation in the Admin Area.
    To change user signup, see UserSignupForm and UserSocialSignupForm.
    """

    class Meta(admin_forms.UserCreationForm.Meta):
        model = User
        fields = ("email",)
        field_classes = {"email": EmailField}
        error_messages = {
            "email": {"unique": _("This email has already been taken.")},
        }


class UserSignupForm(SignupForm):
    aceptar_condiciones = forms.BooleanField(
        label="He leído las condiciones de uso y las acepto",
        required=True,
    )
    aceptar_reglas_foro = forms.BooleanField(
        label="He leído las reglas de participación en el foro y las acepto",
        required=True,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aceptar_condiciones"].help_text = format_html(
            '<a href="{}" target="_blank" rel="noopener">Condiciones de uso</a> y '
            '<a href="{}" target="_blank" rel="noopener">aviso de privacidad</a>. '
            "Los mapas externos se eligen por separado.",
            reverse("privacidad:condiciones"),
            reverse("privacidad:aviso"),
        )
        self.fields["aceptar_reglas_foro"].help_text = format_html(
            '<a href="{}" target="_blank" rel="noopener">Reglas de participación '
            "en el foro</a>.",
            reverse("comunidades:reglas"),
        )

    @transaction.atomic
    def save(self, request):

        user = super().save(request)
        AceptacionCondiciones.objects.create(usuario=user, version=VERSION)
        AceptacionReglasForo.objects.create(usuario=user, version=VERSION)
        return user


class UserSocialSignupForm(SocialSignupForm):
    """
    Renders the form when user has signed up using social accounts.
    Default fields will be added automatically.
    See UserSignupForm otherwise.
    """


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "name",
            "fecha_nacimiento",
            "genero",
            "telefono",
            "direccion",
            "talentos",
        ]
        widgets = {"fecha_nacimiento": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in ["name", "fecha_nacimiento", "genero", "telefono", "direccion"]:
            self.fields[campo].required = True

    def clean_fecha_nacimiento(self):
        fecha = self.cleaned_data["fecha_nacimiento"]
        hoy = timezone.localdate()
        if fecha > hoy:
            msg = "La fecha de nacimiento no puede ser futura."
            raise forms.ValidationError(msg)
        if fecha < hoy.replace(year=hoy.year - 120):
            msg = "Ingresa una fecha de nacimiento válida."
            raise forms.ValidationError(msg)
        return fecha


class FotoPerfilForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["foto"]
