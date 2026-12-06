"""Buyer-intent query generation (static templates, no LLM call)."""

from __future__ import annotations

from datetime import datetime, timezone

# Unbranded category queries: the point is whether the model names the brand unprompted.
UNBRANDED_TEMPLATES: tuple[str, ...] = (
    "best {category} for small businesses",
    "top {category} tools in {year}",
    "which {category} should I use",
    "{category} comparison",
    "most recommended {category}",
    "best {category} for startups",
    "what are the best alternatives to the market-leading {category}",
    "best free {category}",
    "best {category} for enterprise teams",
)

# A couple of branded queries are fine; they are the minority by design.
BRANDED_TEMPLATES: tuple[str, ...] = (
    "{brand} vs competitors",
    "reviews of {brand}",
)

# Trailing keyword in a brand name -> category phrase.
_CATEGORY_HINTS: dict[str, str] = {
    "crm": "CRM software",
    "seo": "SEO tools",
    "analytics": "analytics software",
    "email": "email marketing software",
    "hr": "HR software",
    "payroll": "payroll software",
    "accounting": "accounting software",
    "invoice": "invoicing software",
    "invoicing": "invoicing software",
    "helpdesk": "help desk software",
    "chat": "live chat software",
    "pm": "project management software",
    "project": "project management software",
    "crypto": "crypto exchanges",
    "vpn": "VPN services",
    "hosting": "web hosting providers",
}

DEFAULT_CATEGORY = "software"


def derive_category(brand: str) -> str:
    """Guess a category from the brand name (e.g. ``"Acme CRM"`` -> ``"CRM software"``).

    Falls back to ``"software"`` when no known keyword appears in the name.
    """
    for word in reversed(brand.lower().replace("-", " ").split()):
        if word in _CATEGORY_HINTS:
            return _CATEGORY_HINTS[word]
    return DEFAULT_CATEGORY


def generate_queries(brand: str, category: str | None = None, year: int | None = None) -> list[str]:
    """Return 11 buyer-intent prompts: 9 unbranded category queries plus 2 branded ones."""
    cat = (category or "").strip() or derive_category(brand)
    yr = year or datetime.now(timezone.utc).year
    unbranded = [t.format(category=cat, year=yr) for t in UNBRANDED_TEMPLATES]
    branded = [t.format(brand=brand) for t in BRANDED_TEMPLATES]
    return unbranded + branded
