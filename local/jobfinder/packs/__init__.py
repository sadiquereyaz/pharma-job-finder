"""Field packs: everything that depends on the person's field (role types, unwanted roles, companies,
starting keywords). The person's own choice is saved as "pack" in data/settings.json."""
import importlib

AVAILABLE = {"pharma": "Pharma (B.Pharm / MBA pharma)", "commerce": "Commerce, banking and finance operations"}


def get(name):
    if name not in AVAILABLE:
        name = "pharma"
    return importlib.import_module(f"jobfinder.packs.{name}")
