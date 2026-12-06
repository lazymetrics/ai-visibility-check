from ai_visibility_check.models import EngineAnswer
from ai_visibility_check.parsing import (
    analyze_answer,
    extract_competitors,
    extract_urls,
    find_position,
    mentions_brand,
)
from ai_visibility_check.queries import generate_queries

from .conftest import LIST_TEXT


def test_queries_unbranded_majority_and_category():
    qs = generate_queries("Acme", "project management software", year=2026)
    assert 8 <= len(qs) <= 12
    branded = [q for q in qs if "acme" in q.lower()]
    assert len(branded) < len(qs) / 2
    assert sum("project management software" in q for q in qs) >= len(qs) - 2
    assert any("2026" in q for q in qs)


def test_queries_derive_category_from_brand():
    qs = generate_queries("Acme CRM")
    assert any("CRM software" in q for q in qs)


def test_mention_positive_and_case_insensitive():
    assert mentions_brand("I'd try Acme for this.", "Acme")
    assert mentions_brand("try ACME, it is fine", "Acme")
    assert mentions_brand("Acme Inc is a vendor", "Acme")
    assert mentions_brand("**Acme**: great", "acme")
    assert mentions_brand("Acme's pricing", "Acme")


def test_mention_word_boundaries():
    assert not mentions_brand("Ace is a hardware chain", "Acme")
    assert not mentions_brand("Acmeify your life", "Acme")
    assert not mentions_brand("Pacmeter", "Acme")


def test_position_numbered_list():
    assert find_position(LIST_TEXT, "Acme CRM") == 2
    assert find_position(LIST_TEXT, "HubSpot") == 1
    assert find_position(LIST_TEXT, "Pipedrive") == 3


def test_position_null_without_list_or_other_names():
    assert find_position("Acme is a decent tool.", "Acme") is None
    assert find_position("Nothing here.", "Acme") is None


def test_position_prose_order():
    text = "Many teams use HubSpot. Others prefer Acme or Pipedrive."
    assert find_position(text, "Acme") == 2


def test_competitors_from_list_exclude_brand():
    comps = extract_competitors(LIST_TEXT, "Acme CRM")
    assert comps == ["HubSpot", "Pipedrive"]


def test_competitors_prose_drops_generic_words():
    text = "Top picks: Salesforce and HubSpot are the Best choices. Overview of tools."
    comps = extract_competitors(text, "Acme")
    assert "Salesforce" in comps and "HubSpot" in comps
    assert "Best" not in comps and "Top" not in comps and "Overview" not in comps


def test_extract_urls_strips_punctuation():
    assert extract_urls("see https://a.com/x, and (https://b.com).") == [
        "https://a.com/x",
        "https://b.com",
    ]


def test_analyze_answer_tags_text_citations():
    ans = EngineAnswer(text=LIST_TEXT + "\nSource: https://t.example/z.", model="m")
    res = analyze_answer(brand="Acme CRM", query="q", engine="openai", answer=ans)
    assert res.mentioned and res.position == 2
    assert [(c.url, c.source) for c in res.citations] == [("https://t.example/z", "text")]
