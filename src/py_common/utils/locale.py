"""Locale codes: a language as written in one country."""

from __future__ import annotations

from enum import StrEnum

from py_common.utils.country import Country
from py_common.utils.language import Language


class Locale(StrEnum):
    """Common locales. The first one of each language is that language's default."""

    @classmethod
    def _missing_(cls, value: object) -> Locale | None:
        """Accept any case, and "_" for "-": Locale("vi_vn") is Locale.VI_VN."""
        return cls.__members__.get(str(value).upper().replace("-", "_"))

    EN_US = "en-US"
    EN_GB = "en-GB"
    FR_FR = "fr-FR"
    JA_JP = "ja-JP"
    KO_KR = "ko-KR"
    TH_TH = "th-TH"
    VI_VN = "vi-VN"
    ZH_CN = "zh-CN"
    ZH_TW = "zh-TW"

    @property
    def language(self) -> Language:
        """Locale.VI_VN -> Language.VI."""
        return Language(self.split("-")[0])

    @property
    def country(self) -> Country:
        """Locale.VI_VN -> Country.VN."""
        return Country(self.split("-")[1])

    @classmethod
    def from_language(cls, language: Language) -> Locale:
        """Language.VI -> Locale.VI_VN. A language with no locale raises ValueError."""
        for locale in cls:
            if locale.language == language:
                return locale
        raise ValueError(f"no locale for language {language}")
