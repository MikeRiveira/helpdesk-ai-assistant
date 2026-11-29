import pytest

from helpdesk.kb import search, tokens


def test_loads_every_article(articles):
    assert [a.id for a in articles] == sorted(a.id for a in articles)
    assert len(articles) == 7 and all(a.title and a.tags and a.body for a in articles)


@pytest.mark.parametrize("query, expected", [
    ("Weird login codes on my phone, I approved one by accident", "KB-001"),
    ("Service printer won't print repair orders, says offline", "KB-002"),
    ("DMS password expired and my account is locked", "KB-003"),
    ("Showroom guest wifi slow, tablets dropping", "KB-004"),
    ("Email from lender says payoff bank account changed", "KB-005"),
    ("New salesperson starting Monday, set up email and DMS", "KB-006"),
    ("Outlook keeps crashing and my mailbox is full", "KB-007"),
])
def test_search_finds_the_right_article(articles, query, expected):
    assert search(articles, query)[0].id == expected


def test_search_edge_cases(articles):
    assert search(articles, "zzz qqq") == []
    assert search([], "printer") == []
    assert len(search(articles, "password email printer wifi", limit=2)) == 2
    assert "the" not in tokens("The printer is down")
