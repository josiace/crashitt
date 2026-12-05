from datetime import date
from unittest.mock import patch

from django.test import Client, TestCase, override_settings

from .crypto import decrypt, encrypt
from .models import AIProvider, Simulation
from .services import simulation as sim_service
from .services.ai import AIError


class CryptoTests(TestCase):
    def test_roundtrip(self):
        token = encrypt("AIzaSyMaSuperCle123456")
        self.assertNotIn("AIzaSy", token)
        self.assertEqual(decrypt(token), "AIzaSyMaSuperCle123456")

    def test_invalid_token_returns_empty(self):
        self.assertEqual(decrypt("pas-un-token-fernet"), "")


class ProviderSelectionTests(TestCase):
    def _make(self, **kwargs):
        provider = AIProvider(provider=AIProvider.Name.GEMINI, model="gemini-2.0-flash")
        provider.api_key = "fake-key"
        for key, value in kwargs.items():
            setattr(provider, key, value)
        provider.save()
        return provider

    def test_orders_by_priority_and_skips_saturated(self):
        self._make(priority=2, daily_limit=10, requests_today=10)
        first = self._make(priority=5, daily_limit=10, requests_today=0)
        from .services.ai import _select_providers

        selected = _select_providers()
        self.assertEqual([p.pk for p in selected], [first.pk])

    def test_forced_provider_wins(self):
        self._make(priority=1, daily_limit=10, requests_today=0)
        forced = self._make(priority=9, daily_limit=10, requests_today=0, force=True)
        from .services.ai import _select_providers

        selected = _select_providers()
        self.assertEqual([p.pk for p in selected], [forced.pk])

    def test_resets_counter_on_new_day(self):
        provider = self._make(priority=1, daily_limit=10, requests_today=10, usage_date=date(2020, 1, 1))
        provider.reset_usage_if_new_day()
        provider.refresh_from_db()
        self.assertEqual(provider.requests_today, 0)


class FallbackTests(TestCase):
    def test_falls_back_to_next_provider_on_error(self):
        from .services.ai import call_ai

        bad = AIProvider(provider=AIProvider.Name.GEMINI, model="m1", priority=1, daily_limit=10)
        bad.api_key = "k1"
        bad.save()
        good = AIProvider(provider=AIProvider.Name.MISTRAL, model="m2", priority=2, daily_limit=10)
        good.api_key = "k2"
        good.save()

        def fake_adapter(provider, system, user):
            if provider.provider == AIProvider.Name.GEMINI:
                raise Exception("boom")
            return '{"ok": true}'

        with patch.dict("core.services.ai._ADAPTERS", {
            AIProvider.Name.GEMINI: fake_adapter,
            AIProvider.Name.MISTRAL: fake_adapter,
        }):
            data, used = call_ai("sys", "user")

        self.assertEqual(data, {"ok": True})
        self.assertIn("Mistral", used)
        good.refresh_from_db()
        self.assertEqual(good.requests_today, 1)

    def test_raises_ai_error_when_all_fail(self):
        from .services.ai import call_ai

        AIProvider.objects.create(provider=AIProvider.Name.GROQ, model="m", daily_limit=10)
        with patch.dict("core.services.ai._ADAPTERS", {}):
            with self.assertRaises(AIError):
                call_ai("sys", "user")


class SimulationServiceTests(TestCase):
    AI_PAYLOAD = {
        "character_level": 7,
        "hp_percent": 22,
        "timeline": [
            {"year": i, "event": f"Événement {i}", "balance": -1000 * i} for i in range(1, 6)
        ],
        "total_lost": 15000,
        "verdict": "Ton banquier a pleuré.",
        "share_title": "J'ai perdu 15 000 € 💀🔥",
    }

    @patch("core.services.simulation.call_ai")
    def test_create_simulation(self, mock_call):
        mock_call.return_value = (dict(self.AI_PAYLOAD), "Google Gemini / gemini-2.0-flash")
        simulation = sim_service.create_simulation("Quitter mon job", 25, "1500-2200", "salarie", "sess-1")

        self.assertEqual(simulation.character_level, 7)
        self.assertEqual(len(simulation.timeline), 5)
        self.assertTrue(Simulation.objects.filter(pk=simulation.pk, slug=simulation.slug).exists())
        self.assertTrue(simulation.og_image_data)
        self.assertGreater(len(simulation.og_image_data), 1000)

    @patch("core.services.simulation.call_ai")
    def test_extreme_values_are_clamped(self, mock_call):
        payload = dict(self.AI_PAYLOAD, character_level=99, hp_percent=-5)
        mock_call.return_value = (payload, "x")
        simulation = sim_service.create_simulation("Test", 30, "800-1500", "salarie", "s")
        self.assertEqual(simulation.character_level, 20)
        self.assertEqual(simulation.hp_percent, 0)

    def test_variable_reward_prompt_present(self):
        self.assertIn("imprévisible", sim_service.SYSTEM_PROMPT)
        self.assertGreater(len(sim_service.RANDOM_DECISIONS), 30)


class FlowTests(TestCase):
    AI_RESPONSE = (
        {
            "character_level": 3,
            "hp_percent": 40,
            "timeline": [{"year": 1, "event": "A", "balance": 100}],
            "total_lost": 5000,
            "verdict": "Oups.",
            "share_title": "Crash testé 💀",
        },
        "x",
    )

    @patch("core.services.simulation.call_ai")
    def test_home_then_result_flow(self, mock_call):
        mock_call.return_value = self.AI_RESPONSE
        client = Client()

        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CRASH TEST")

        response = client.post("/", {
            "decision": "Acheter un étalon",
            "age": "28",
            "income_range": "1500-2200",
            "status": "salarie",
        })
        self.assertEqual(response.status_code, 302)

        simulation = Simulation.objects.latest("pk")
        response = client.get(f"/s/{simulation.slug}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Acheter un étalon")

    @patch("core.services.simulation.call_ai")
    def test_result_is_blurred_for_visitors(self, mock_call):
        mock_call.return_value = self.AI_RESPONSE
        creator = Client()
        creator.post("/", {"decision": "X", "age": "30", "income_range": "0-800", "status": "salarie"})
        simulation = Simulation.objects.latest("pk")

        visitor = Client()
        response = visitor.get(f"/s/{simulation.slug}/")
        self.assertContains(response, "blurred")
        self.assertContains(response, "Fais ton propre Crash Test")

    @patch("core.services.simulation.call_ai")
    def test_og_image_served_from_database(self, mock_call):
        mock_call.return_value = self.AI_RESPONSE
        client = Client()
        client.post("/", {"decision": "OG", "age": "30", "income_range": "0-800", "status": "salarie"})
        simulation = Simulation.objects.latest("pk")

        response = client.get(f"/og/{simulation.slug}.png")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(client.get("/og/inconnu.png").status_code, 404)

    @override_settings(DAILY_SIMULATION_LIMIT=1)
    @patch("core.services.simulation.call_ai")
    def test_daily_rate_limit(self, mock_call):
        mock_call.return_value = (
            {
                "character_level": 1, "hp_percent": 10,
                "timeline": [], "total_lost": 0, "verdict": "v", "share_title": "t",
            },
            "x",
        )
        client = Client()
        payload = {"decision": "X", "age": "30", "income_range": "0-800", "status": "salarie"}
        self.assertEqual(client.post("/", payload).status_code, 302)
        response = client.post("/", payload)
        self.assertEqual(response.status_code, 429)
