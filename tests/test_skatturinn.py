import asyncio

from scripts import skatturinn


def test_chain_omits_unavailable_owner_kennitala(monkeypatch):
    async def fake_get_company_info(kennitala):
        return skatturinn.Company(
            kennitala=kennitala,
            name="Example ehf.",
            beneficial_owners=[
                skatturinn.Owner(
                    name="Owner Without KT",
                    birth_year_month="1980-JANÚAR",
                ),
                skatturinn.Owner(
                    name="Owner With KT",
                    kennitala="010180-1234",
                ),
            ],
        )

    monkeypatch.setattr(skatturinn, "get_company_info", fake_get_company_info)

    chain = asyncio.run(skatturinn.map_ownership_chain("5012043070"))

    assert "kennitala" not in chain["owners"][0]
    assert chain["owners"][0]["birth_year_month"] == "1980-JANÚAR"
    assert chain["owners"][1]["kennitala"] == "0101801234"


# --- the registry answering 200 with the bare search form -------------------
#
# From 2026-12-31 the lookup route returns the empty search form (no <h1>, no
# result block, no "no results" sentence) for every kennitala, including an
# all-zero one. That is the upstream lookup not resolving, not a markup change.

import importlib.util
import pathlib

import httpx
import pytest

from scripts import health_summary

_FIXTURES = pathlib.Path(__file__).parent / "fixtures"
_BARE_FORM = (_FIXTURES / "skatturinn_bare_search_form.html").read_text(encoding="utf-8")
_COMPANY = (
    '<html><body><h1 class="pageheading">Festi hf. (541206-2010)</h1>'
    "<table><tr data-itemid=\"1\" data-typeid=\"1\"></tr></table></body></html>"
)


def _mock_client(body: str) -> httpx.Client:
    return httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, text=body, headers={"content-type": "text/html;charset=UTF-8"}
            )
        ),
        follow_redirects=True,
    )


def test_bare_search_form_is_recognised():
    assert skatturinn.is_bare_search_form(_BARE_FORM)


def test_company_page_is_not_a_bare_search_form():
    assert not skatturinn.is_bare_search_form(_COMPANY)


def test_get_company_info_returns_none_for_bare_search_form(monkeypatch):
    real = httpx.AsyncClient

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(
            lambda request: httpx.Response(200, text=_BARE_FORM)
        )
        return real(*args, **kwargs)

    monkeypatch.setattr(skatturinn.httpx, "AsyncClient", factory)

    # Before the fix this came back as Company(name="Unknown").
    assert asyncio.run(skatturinn.get_company_info("5402062010")) is None


def _probe_module():
    path = pathlib.Path(__file__).parent / "health" / "test_skatturinn.py"
    spec = importlib.util.spec_from_file_location("skatturinn_probe_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_probe_reports_bare_search_form_as_upstream_infra_failure():
    probe = _probe_module()
    with pytest.raises(AssertionError) as exc:
        probe.fetch_company_page(_mock_client(_BARE_FORM), "5402062010")
    message = f"AssertionError: {exc.value}"
    assert "UpstreamEmptyResponse" in message
    assert health_summary.classify(message)[1] == "infra"


def test_probe_passes_a_real_company_page_through():
    probe = _probe_module()
    assert "<h1" in probe.fetch_company_page(_mock_client(_COMPANY), "5402062010")


def test_upstream_empty_response_classifies_as_infra():
    assert health_summary.classify("AssertionError: UpstreamEmptyResponse: x")[1] == "infra"
