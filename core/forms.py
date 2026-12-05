from django import forms

from .services.simulation import INCOME_RANGES, RANDOM_DECISIONS, STATUSES


class SimulationForm(forms.Form):
    decision = forms.CharField(
        label="Ta décision",
        max_length=500,
        widget=forms.Textarea(attrs={
            "rows": 2,
            "placeholder": "Ex : Tout plaquer pour ouvrir un kebab à Châteauroux...",
            "id": "decision-input",
        }),
    )
    age = forms.IntegerField(
        label="Ton âge",
        min_value=14,
        max_value=99,
        widget=forms.NumberInput(attrs={"placeholder": "Ex : 24"}),
    )
    income_range = forms.ChoiceField(label="Ton revenu mensuel", choices=INCOME_RANGES)
    status = forms.ChoiceField(label="Ta situation", choices=STATUSES)
