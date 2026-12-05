"""Génération de l'image OpenGraph 1200x630 d'un résultat de Crash Test."""
import io

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1200, 630
BG_COLOR = (12, 12, 20)
ACCENT = (255, 59, 92)
GREEN = (46, 213, 115)
TEXT = (240, 240, 245)
MUTED = (130, 130, 150)


def _font(size: int, bold: bool = False):
    candidates = (
        ["DejaVuSans-Bold.ttf"] if bold else ["DejaVuSans.ttf", "DejaVuSans-Bold.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _center(draw: ImageDraw.ImageDraw, y: int, text: str, font, fill) -> None:
    bbox = draw.textbbox((0, 0), text, font=font)
    draw.text(((WIDTH - (bbox[2] - bbox[0])) / 2, y), text, font=font, fill=fill)


def generate_og_image(simulation) -> bytes | None:
    """Rend l'image de partage. Retourne les octets PNG, ou None en cas d'échec."""
    try:
        image = Image.new("RGB", (WIDTH, HEIGHT), BG_COLOR)
        draw = ImageDraw.Draw(image)

        for x in range(0, WIDTH, 40):
            draw.line([(x, 0), (x, HEIGHT)], fill=(20, 20, 32), width=1)
        for y in range(0, HEIGHT, 40):
            draw.line([(0, y), (WIDTH, y)], fill=(20, 20, 32), width=1)

        draw.rounded_rectangle([(40, 40), (WIDTH - 40, HEIGHT - 40)], radius=24, outline=ACCENT, width=4)

        _center(draw, 80, "CRASH TEST", _font(44, bold=True), TEXT)
        _center(draw, 150, f"Niveau {simulation.character_level} — {simulation.decision[:60]}", _font(26), MUTED)

        gained = simulation.total_lost < 0
        total_text = simulation.total_lost_display
        if len(total_text) > 16:
            total_text = total_text.replace(" €", "€")
        _center(draw, 235, total_text, _font(110, bold=True), GREEN if gained else ACCENT)

        _center(draw, 400, "perdus en 5 ans" if not gained else "gagnés en 5 ans (rare !)", _font(30), MUTED)

        verdict = simulation.verdict
        if len(verdict) > 80:
            verdict = verdict[:77] + "..."
        _center(draw, 470, f"« {verdict} »", _font(28), TEXT)

        _center(draw, 550, "Tu ferais mieux ? Fais ton propre Crash Test →", _font(26, bold=True), ACCENT)

        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()
    except Exception:  # noqa: BLE001 — une image ratée ne doit jamais bloquer une simulation
        return None
