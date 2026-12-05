from django.contrib import admin, messages

from .models import AIProvider, DailyUsage, Simulation
from .services.ai import test_provider


@admin.register(AIProvider)
class AIProviderAdmin(admin.ModelAdmin):
    list_display = (
        "provider",
        "model",
        "priority",
        "is_active",
        "force",
        "daily_limit",
        "requests_today",
        "masked_key_display",
    )
    list_editable = ("priority", "is_active", "force", "daily_limit")
    list_filter = ("provider", "is_active", "force")
    actions = ["test_keys"]
    readonly_fields = ("requests_today", "usage_date", "masked_key_display")

    fieldsets = (
        (
            "Fournisseur",
            {
                "fields": (
                    "provider",
                    "model",
                    "api_key_encrypted",
                    "masked_key_display",
                )
            },
        ),
        (
            "Stratégie",
            {
                "fields": ("priority", "is_active", "force", "daily_limit"),
                "description": (
                    "Bascule automatique : le système utilise les fournisseurs actifs "
                    "par priorité et passe au suivant en cas d'erreur ou de quota épuisé. "
                    "Coche « Forcer » pour n'utiliser que celui-ci."
                ),
            },
        ),
        (
            "Usage",
            {"fields": ("requests_today", "usage_date"), "classes": ("collapse",)},
        ),
    )

    @admin.display(description="Clé actuelle")
    def masked_key_display(self, obj) -> str:
        return obj.masked_key

    def save_model(self, request, obj, form, change):
        # La clé saisie en clair est chiffrée à la sauvegarde.
        raw = form.cleaned_data.get("api_key_encrypted") or ""
        if raw and raw != obj.api_key_encrypted:
            obj.api_key = raw.strip()
        super().save_model(request, obj, form, change)

    @admin.action(description="⚡ Tester les clés sélectionnées")
    def test_keys(self, request, queryset):
        for provider in queryset:
            ok, detail = test_provider(provider)
            if ok:
                messages.success(
                    request,
                    f"{provider.get_provider_display()} ({provider.model}) : ✅ {detail}",
                )
            else:
                messages.error(
                    request,
                    f"{provider.get_provider_display()} ({provider.model}) : ❌ {detail}",
                )


@admin.register(Simulation)
class SimulationAdmin(admin.ModelAdmin):
    list_display = ("slug", "decision", "character_level", "total_lost", "view_count", "provider_used", "created_at")
    list_filter = ("status", "income_range")
    search_fields = ("slug", "decision", "verdict")
    readonly_fields = (
        "slug",
        "character_level",
        "hp_percent",
        "timeline",
        "total_lost",
        "verdict",
        "share_title",
        "creator_session",
        "provider_used",
        "view_count",
        "created_at",
    )


@admin.register(DailyUsage)
class DailyUsageAdmin(admin.ModelAdmin):
    list_display = ("session_key", "day", "count")
    list_filter = ("day",)
