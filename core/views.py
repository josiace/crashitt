import io
import random

from django.conf import settings
from django.db.models import F
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import SimulationForm
from .models import Simulation
from .services import simulation as sim_service
from .services.ai import AIError


def _ensure_session(request) -> str:
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def home(request):
    if request.method == "POST":
        return _create_simulation(request)

    form = SimulationForm()
    suggestions = random.sample(sim_service.RANDOM_DECISIONS, 6)
    remaining = max(
        0,
        settings.DAILY_SIMULATION_LIMIT
        - sim_service.daily_count(_ensure_session(request)),
    )
    return render(
        request,
        "core/home.html",
        {
            "form": form,
            "suggestions": suggestions,
            "remaining": remaining,
            "random_decisions": sim_service.RANDOM_DECISIONS,
        },
    )


def _create_simulation(request):
    session_key = _ensure_session(request)

    if sim_service.daily_count(session_key) >= settings.DAILY_SIMULATION_LIMIT:
        return render(
            request,
            "core/error.html",
            {
                "title": "Quota atteint !",
                "message": "Tu as épuisé tes 5 Crash Tests du jour. Reviens demain pour ruiner une nouvelle vie.",
            },
            status=429,
        )

    form = SimulationForm(request.POST)
    if not form.is_valid():
        return render(
            request,
            "core/home.html",
            {
                "form": form,
                "suggestions": random.sample(sim_service.RANDOM_DECISIONS, 6),
                "remaining": settings.DAILY_SIMULATION_LIMIT
                - sim_service.daily_count(session_key),
                "random_decisions": sim_service.RANDOM_DECISIONS,
            },
            status=400,
        )

    try:
        simulation = sim_service.create_simulation(
            decision=form.cleaned_data["decision"],
            age=form.cleaned_data["age"],
            income_range=form.cleaned_data["income_range"],
            status=form.cleaned_data["status"],
            session_key=session_key,
        )
    except AIError:
        return render(
            request,
            "core/error.html",
            {
                "title": "Trop de monde !",
                "message": "Nos serveurs explosent de demandes de crash. Réessaie dans quelques minutes.",
            },
            status=503,
        )

    sim_service.record_usage(session_key)
    return redirect("core:result", slug=simulation.slug)


@require_http_methods(["GET"])
def og_png(request, slug: str):
    """Image OpenGraph stockée en base (le disque Render est éphémère)."""
    simulation = get_object_or_404(Simulation, slug=slug)
    if not simulation.og_image_data:
        raise Http404
    return FileResponse(
        io.BytesIO(simulation.og_image_data),
        content_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


def result(request, slug: str):
    simulation = get_object_or_404(Simulation, slug=slug)
    session_key = _ensure_session(request)
    is_creator = simulation.creator_session == session_key

    if not is_creator:
        Simulation.objects.filter(pk=simulation.pk).update(
            view_count=F("view_count") + 1
        )

    share_url = request.build_absolute_uri(f"/s/{simulation.slug}/")
    return render(
        request,
        "core/result.html",
        {
            "sim": simulation,
            "is_creator": is_creator,
            "share_url": share_url,
            "share_text": simulation.share_title or simulation.verdict,
        },
    )
