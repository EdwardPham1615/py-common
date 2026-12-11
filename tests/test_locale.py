"""Country, language and locale codes."""

from __future__ import annotations

from typing import Annotated

import pytest
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient

from py_common.utils import Country, Language, Locale


def test_any_case_is_accepted() -> None:
    assert Country("vn") is Country.VN
    assert Language("VI") is Language.VI
    assert Locale("vi-vn") is Locale.VI_VN
    assert Locale("vi_VN") is Locale.VI_VN


@pytest.mark.parametrize("enum", [Country, Language, Locale])
def test_an_unknown_code_is_refused(enum: type[Country] | type[Language] | type[Locale]) -> None:
    with pytest.raises(ValueError, match="is not a valid"):
        enum("??")


@pytest.mark.parametrize("member", [*Country, *Language])
def test_every_member_is_named_after_its_code(member: Country | Language) -> None:
    assert member.name == member.value.upper()


def test_the_languages_of_a_country() -> None:
    assert Country.VN.languages == (Language.VI,)
    assert Country.CH.languages == (Language.DE, Language.FR, Language.IT)
    assert [country for country in Country if not country.languages] == [Country.AQ]


def test_the_countries_of_a_language() -> None:
    assert Language.VI.countries == [Country.VN]
    assert Language.DE.countries == [
        Country.AT,
        Country.BE,
        Country.CH,
        Country.DE,
        Country.LI,
        Country.LU,
    ]
    assert Language.LA.countries == []


@pytest.mark.parametrize("locale", Locale)
def test_the_language_of_a_locale_is_spoken_in_its_country(locale: Locale) -> None:
    assert locale.language in locale.country.languages


@pytest.mark.parametrize("locale", Locale)
def test_a_locale_is_a_language_and_a_country(locale: Locale) -> None:
    assert locale == f"{locale.language}-{locale.country}"
    assert locale.name == f"{locale.language.name}_{locale.country.name}"


@pytest.mark.parametrize(
    ("language", "locale"),
    [
        (Language.VI, Locale.VI_VN),
        (Language.EN, Locale.EN_US),
        (Language.ZH, Locale.ZH_CN),
    ],
)
def test_the_default_locale_of_a_language(language: Language, locale: Locale) -> None:
    assert Locale.from_language(language) is locale


def test_a_language_without_a_locale_is_refused() -> None:
    with pytest.raises(ValueError, match="no locale for language la"):
        Locale.from_language(Language.LA)


def test_a_locale_header() -> None:
    app = FastAPI()

    @app.get("/")
    def home(x_locale: Annotated[Locale, Header()] = Locale.EN_US) -> str:
        return x_locale.language

    client = TestClient(app)
    assert client.get("/").json() == "en"
    assert client.get("/", headers={"X-Locale": "vi-VN"}).json() == "vi"
    assert client.get("/", headers={"X-Locale": "xx"}).status_code == 422
