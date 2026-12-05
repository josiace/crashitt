"""Métier des simulations : prompt, création, récompense variable (pas de cache du verdict)."""
import json
import secrets
from datetime import date

from django.core.files.base import ContentFile

from ..models import DailyUsage, Simulation
from .ai import call_ai
from .og_image import generate_og_image

SYSTEM_PROMPT = """Tu es le moteur d'un jeu en ligne français "Crash Test" : on simule les 5 prochaines années d'une personne après une décision financière (souvent catastrophique), façon écran de fin de jeu vidéo.

Réponds UNIQUEMENT en JSON valide, sans markdown, avec exactement ces clés :
{
  "character_level": <entier 1 à 20, niveau du personnage financier>,
  "hp_percent": <entier 0 à 100, santé financière après 5 ans>,
  "timeline": [5 objets {"year": <1 à 5>, "event": "<fait marquant, une phrase, drôle>", "balance": <entier, solde en euros, négatif si dettes>}],
  "total_lost": <entier, argent perdu au total en euros (0 si gagné, négatif si gagné de l'argent)>,
  "verdict": "<punchline mémorable d'une seule phrase>",
  "share_title": "<titre court de 6 à 10 mots pour un partage sur les réseaux, avec 1 ou 2 emojis>"
}

Ton : drôle, sans jugement, bienveillant, jamais moralisateur. Chiffres réalistes pour la France (revenus, loyers, impôts, inflation). Les montants doivent être crédibles et cohérents entre la timeline et total_lost.

IMPORTANT : sois imprévisible. Deux simulations de la même décision doivent donner des destins différents (parfois le pire, parfois une survie inattendue, rarement un succès — environ 2 chances sur 100, marque-le comme exceptionnel dans le verdict)."""

INCOME_RANGES = [
    ("0-800", "Moins de 800 €"),
    ("800-1500", "800 à 1 500 €"),
    ("1500-2200", "1 500 à 2 200 €"),
    ("2200-3200", "2 200 à 3 200 €"),
    ("3200-5000", "3 200 à 5 000 €"),
    ("5000+", "Plus de 5 000 €"),
]

STATUSES = [
    ("etudiant", "Étudiant·e"),
    ("salarie", "Salarié·e"),
    ("independant", "Indépendant·e"),
    ("sans-emploi", "Sans emploi"),
    ("retraite", "Retraité·e"),
]

RANDOM_DECISIONS = [
    "Tout plaquer pour ouvrir un kebab à Châteauroux",
    "Acheter un étalon de course pur-sang",
    "Investir mes économies dans des NFT de singes",
    "Quitter mon job sans plan B",
    "Acheter cette voiture à 30 000 € à crédit",
    "Lancer ma marque de soda au concombre",
    "Devenir influenceur fitness à plein temps",
    "Ouvrir un escape game dans ma petite ville",
    "Mettre tout mon argent dans une crypto inconnue dont le logo est un canard",
    "Acheter un restaurant avec mon beau-frère",
    "Emprunter 50 000 € pour financer mon album de rap",
    "Acheter 200 panneaux solaires pour revendre l'électricité",
    "Devenir marchand de sneakers",
    "Investir dans une ferme d'escargots au Pérou",
    "Lancer une app mobile avec mes économies",
    "Acheter un van et le transformer en food truck de nouilles",
    "Jouer au loto tous les jours pendant 5 ans avec mon budget courses",
    "Créer une marque de vêtements éco-responsables sans le sou",
    "Acheter un appartement en viager",
    "Ouvrir une salle de sport dans une zone industrielle",
    "Devenir trader à temps plein avec 3 000 €",
    "Financer un film avec mes copains",
    "Acheter un château en Ecosse pour en faire un Airbnb",
    "Lancer une station de radio locale",
    "Ouvrir un cybercafé en 2026",
    "Acheter une montgolfière pour faire des baptêmes",
    "Vendre ma maison pour acheter un bateau-habitation",
    "Créer un parc aquatique gonflable itinérant",
    "Investir dans une Start-up de café en capsules pour chiens",
    "Ouvrir un musée du plastique",
    "Tout miser sur un tournoi de poker à Dubaï",
    "Acheter un frigo connecté premium à 8 000 €",
    "Financer mes études avec 5 crédits à la consommation",
    "Lancer une chaîne YouTube sur la philatélie",
    "Acheter une carrière de granit pour la transformer en salle de concert",
    "Créer un service de livraison de soupes à 3 h du matin",
    "Devenir sophrologue pour chats",
    "Ouvrir un bar à plantes carnivores",
    "Acheter des actions d'une entreprise que j'ai vue dans un rêve",
    "Monter un élevage de pigeons de course urbain",
    "Financer une expédition pour chercher le Loch Ness",
    "Ouvrir une laverie automatique sans étude de marché",
    "Investir mes 10 000 € dans une machine à écrire connectée",
    "Lancer un service delocation de poneys par abonnement",
    "Acheter une vignette de Franco Colapinto pour 15 000 €",
    "Créer un wrestling à domicile avec mes voisins",
    "Ouvrir un restaurant de fusion breton-mexicain",
    "Emprunter pour un mariage à Dubaï",
    "Acheter une pilule miracle minceur à revendre",
    "Investir dans la ferme de crevettes de mon cousin",
    "Lancer une plateforme de streaming concurrente de Netflix",
    "Acheter un planeur sur eBay",
    "Devenir patineur artistique à 34 ans",
    "Ouvrir une crèche pour chiens avec spa",
    "Mettre mes économies dans une pyramid scheme de bougies",
    "Acheter un îlot désert à revendre aux touristes",
    "Créer un musée de la chaussette orpheline",
    "Devenir vendeur de contrats d'assurance door-to-door",
    "Ouvrir un dojo de kung-fu à Vegas",
    "Investir 20 000 € dans une pépinière de bonsaïs de luxe",
]


def build_user_prompt(decision: str, age: int, income_range: str, status: str) -> str:
    income_label = dict(INCOME_RANGES).get(income_range, income_range)
    status_label = dict(STATUSES).get(status, status)
    return (
        f"Profil : {age} ans, revenu {income_label} par mois, {status_label}.\n"
        f'Décision à simuler : "{decision}"\n'
        "Génère la fiche de résultat en JSON strict."
    )


def create_simulation(decision: str, age: int, income_range: str, status: str, session_key: str) -> Simulation:
    """Lance la simulation IA et crée la Simulation (jamais deux fois le même verdict)."""
    data, provider_used = call_ai(SYSTEM_PROMPT, build_user_prompt(decision, age, income_range, status))

    timeline = []
    for event in data.get("timeline", [])[:5]:
        timeline.append(
            {
                "year": int(event.get("year", len(timeline) + 1)),
                "event": str(event.get("event", ""))[:200],
                "balance": int(event.get("balance", 0)),
            }
        )

    simulation = Simulation.objects.create(
        slug=secrets.token_urlsafe(6),
        decision=decision.strip()[:500],
        age=age,
        income_range=income_range,
        status=status,
        character_level=max(1, min(20, int(data.get("character_level", 5)))),
        hp_percent=max(0, min(100, int(data.get("hp_percent", 50)))),
        timeline=timeline,
        total_lost=int(data.get("total_lost", 0)),
        verdict=str(data.get("verdict", ""))[:300],
        share_title=str(data.get("share_title", ""))[:200],
        creator_session=session_key,
        provider_used=provider_used,
    )

    image = generate_og_image(simulation)
    if image:
        simulation.og_image.save(f"{simulation.slug}.png", ContentFile(image), save=True)

    return simulation


def record_usage(session_key: str) -> None:
    usage, _ = DailyUsage.objects.get_or_create(session_key=session_key, day=date.today())
    usage.count += 1
    usage.save(update_fields=["count"])


def daily_count(session_key: str) -> int:
    usage = DailyUsage.objects.filter(session_key=session_key, day=date.today()).first()
    return usage.count if usage else 0
