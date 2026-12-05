import uuid
from datetime import date

from django.db import models

from .crypto import decrypt, encrypt


class AIProvider(models.Model):
    """Fournisseur d'IA gratuit, géré depuis l'admin Django."""

    class Name(models.TextChoices):
        GEMINI = "gemini", "Google Gemini"
        MISTRAL = "mistral", "Mistral AI"
        GROQ = "groq", "Groq"
        OPENROUTER = "openrouter", "OpenRouter"

    provider = models.CharField("fournisseur", max_length=20, choices=Name.choices)
    model = models.CharField(
        "modèle", max_length=100, help_text="ex : gemini-2.0-flash, mistral-small-latest, llama-3.1-8b-instant"
    )
    api_key_encrypted = models.TextField("clé API (chiffrée)")
    priority = models.PositiveIntegerField(
        "priorité", default=10, help_text="1 = utilisé en premier"
    )
    is_active = models.BooleanField("actif", default=True)
    force = models.BooleanField(
        "forcer",
        default=False,
        help_text="Utiliser uniquement ce fournisseur, ignorer la bascule automatique",
    )
    daily_limit = models.PositiveIntegerField(
        "quota/jour", default=1000, help_text="Quota gratuit déclaré du fournisseur"
    )
    requests_today = models.PositiveIntegerField("requêtes aujourd'hui", default=0)
    usage_date = models.DateField("date d'usage", default=date.today)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["priority", "id"]
        verbose_name = "fournisseur IA"
        verbose_name_plural = "fournisseurs IA"

    def __str__(self):
        return f"{self.get_provider_display()} — {self.model} (priorité {self.priority})"

    @property
    def api_key(self) -> str:
        return decrypt(self.api_key_encrypted)

    @api_key.setter
    def api_key(self, raw: str) -> None:
        self.api_key_encrypted = encrypt(raw)

    @property
    def masked_key(self) -> str:
        key = self.api_key
        if not key:
            return "—"
        return f"{key[:6]}••••••{key[-3:]}" if len(key) > 9 else "••••••"

    def reset_usage_if_new_day(self) -> None:
        today = date.today()
        if self.usage_date != today:
            self.usage_date = today
            self.requests_today = 0
            self.save(update_fields=["usage_date", "requests_today"])

    @property
    def has_quota_left(self) -> bool:
        return self.requests_today < self.daily_limit


class Simulation(models.Model):
    """Résultat d'un Crash Test, partageable publiquement via son slug."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.CharField("slug de partage", max_length=12, unique=True, db_index=True)

    decision = models.TextField("décision")
    age = models.PositiveIntegerField("âge")
    income_range = models.CharField("revenu mensuel", max_length=30)
    status = models.CharField("statut", max_length=30)

    character_level = models.PositiveIntegerField(default=1)
    hp_percent = models.PositiveIntegerField(default=100)
    timeline = models.JSONField(default=list)
    total_lost = models.BigIntegerField(default=0)
    verdict = models.TextField(blank=True)
    share_title = models.CharField(max_length=200, blank=True)

    creator_session = models.CharField(max_length=64, blank=True, db_index=True)
    provider_used = models.CharField(max_length=60, blank=True)
    og_image_data = models.BinaryField(blank=True, null=True, editable=False)
    view_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "simulation"
        verbose_name_plural = "simulations"

    def __str__(self):
        return f"[{self.slug}] {self.decision[:60]}"

    @property
    def total_lost_display(self) -> str:
        if self.total_lost < 0:
            return f"+{abs(self.total_lost):,} €".replace(",", " ")
        return f"{self.total_lost:,} €".replace(",", " ")


class DailyUsage(models.Model):
    """Rate limit : nombre de simulations par session et par jour."""

    session_key = models.CharField(max_length=64, db_index=True)
    day = models.DateField(default=date.today, db_index=True)
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["session_key", "day"], name="unique_session_day")
        ]
        verbose_name = "usage quotidien"
        verbose_name_plural = "usages quotidiens"

    def __str__(self):
        return f"{self.session_key} — {self.day} — {self.count}"
