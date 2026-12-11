"""Language codes."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from py_common.utils.country import Country


class Language(StrEnum):
    """ISO 639-1 languages."""

    @classmethod
    def _missing_(cls, value: object) -> Language | None:
        """Accept any case: Language("VI") is Language.VI."""
        return cls.__members__.get(str(value).upper())

    AA = "aa"  # Afar
    AB = "ab"  # Abkhazian
    AE = "ae"  # Avestan
    AF = "af"  # Afrikaans
    AK = "ak"  # Akan
    AM = "am"  # Amharic
    AN = "an"  # Aragonese
    AR = "ar"  # Arabic
    AS = "as"  # Assamese
    AV = "av"  # Avaric
    AY = "ay"  # Aymara
    AZ = "az"  # Azerbaijani
    BA = "ba"  # Bashkir
    BE = "be"  # Belarusian
    BG = "bg"  # Bulgarian
    BI = "bi"  # Bislama
    BM = "bm"  # Bambara
    BN = "bn"  # Bengali
    BO = "bo"  # Tibetan
    BR = "br"  # Breton
    BS = "bs"  # Bosnian
    CA = "ca"  # Catalan
    CE = "ce"  # Chechen
    CH = "ch"  # Chamorro
    CO = "co"  # Corsican
    CR = "cr"  # Cree
    CS = "cs"  # Czech
    CU = "cu"  # Church Slavonic
    CV = "cv"  # Chuvash
    CY = "cy"  # Welsh
    DA = "da"  # Danish
    DE = "de"  # German
    DV = "dv"  # Divehi
    DZ = "dz"  # Dzongkha
    EE = "ee"  # Ewe
    EL = "el"  # Greek
    EN = "en"  # English
    EO = "eo"  # Esperanto
    ES = "es"  # Spanish
    ET = "et"  # Estonian
    EU = "eu"  # Basque
    FA = "fa"  # Persian
    FF = "ff"  # Fulah
    FI = "fi"  # Finnish
    FJ = "fj"  # Fijian
    FO = "fo"  # Faroese
    FR = "fr"  # French
    FY = "fy"  # Western Frisian
    GA = "ga"  # Irish
    GD = "gd"  # Scottish Gaelic
    GL = "gl"  # Galician
    GN = "gn"  # Guarani
    GU = "gu"  # Gujarati
    GV = "gv"  # Manx
    HA = "ha"  # Hausa
    HE = "he"  # Hebrew
    HI = "hi"  # Hindi
    HO = "ho"  # Hiri Motu
    HR = "hr"  # Croatian
    HT = "ht"  # Haitian Creole
    HU = "hu"  # Hungarian
    HY = "hy"  # Armenian
    HZ = "hz"  # Herero
    IA = "ia"  # Interlingua
    ID = "id"  # Indonesian
    IE = "ie"  # Interlingue
    IG = "ig"  # Igbo
    II = "ii"  # Sichuan Yi
    IK = "ik"  # Inupiaq
    IO = "io"  # Ido
    IS = "is"  # Icelandic
    IT = "it"  # Italian
    IU = "iu"  # Inuktitut
    JA = "ja"  # Japanese
    JV = "jv"  # Javanese
    KA = "ka"  # Georgian
    KG = "kg"  # Kongo
    KI = "ki"  # Kikuyu
    KJ = "kj"  # Kuanyama
    KK = "kk"  # Kazakh
    KL = "kl"  # Kalaallisut
    KM = "km"  # Khmer
    KN = "kn"  # Kannada
    KO = "ko"  # Korean
    KR = "kr"  # Kanuri
    KS = "ks"  # Kashmiri
    KU = "ku"  # Kurdish
    KV = "kv"  # Komi
    KW = "kw"  # Cornish
    KY = "ky"  # Kyrgyz
    LA = "la"  # Latin
    LB = "lb"  # Luxembourgish
    LG = "lg"  # Ganda
    LI = "li"  # Limburgan
    LN = "ln"  # Lingala
    LO = "lo"  # Lao
    LT = "lt"  # Lithuanian
    LU = "lu"  # Luba-Katanga
    LV = "lv"  # Latvian
    MG = "mg"  # Malagasy
    MH = "mh"  # Marshallese
    MI = "mi"  # Maori
    MK = "mk"  # Macedonian
    ML = "ml"  # Malayalam
    MN = "mn"  # Mongolian
    MR = "mr"  # Marathi
    MS = "ms"  # Malay
    MT = "mt"  # Maltese
    MY = "my"  # Burmese
    NA = "na"  # Nauru
    NB = "nb"  # Norwegian Bokmål
    ND = "nd"  # North Ndebele
    NE = "ne"  # Nepali
    NG = "ng"  # Ndonga
    NL = "nl"  # Dutch
    NN = "nn"  # Norwegian Nynorsk
    NO = "no"  # Norwegian
    NR = "nr"  # South Ndebele
    NV = "nv"  # Navajo
    NY = "ny"  # Chichewa
    OC = "oc"  # Occitan
    OJ = "oj"  # Ojibwa
    OM = "om"  # Oromo
    OR = "or"  # Odia
    OS = "os"  # Ossetian
    PA = "pa"  # Punjabi
    PI = "pi"  # Pali
    PL = "pl"  # Polish
    PS = "ps"  # Pashto
    PT = "pt"  # Portuguese
    QU = "qu"  # Quechua
    RM = "rm"  # Romansh
    RN = "rn"  # Rundi
    RO = "ro"  # Romanian
    RU = "ru"  # Russian
    RW = "rw"  # Kinyarwanda
    SA = "sa"  # Sanskrit
    SC = "sc"  # Sardinian
    SD = "sd"  # Sindhi
    SE = "se"  # Northern Sami
    SG = "sg"  # Sango
    SI = "si"  # Sinhala
    SK = "sk"  # Slovak
    SL = "sl"  # Slovenian
    SM = "sm"  # Samoan
    SN = "sn"  # Shona
    SO = "so"  # Somali
    SQ = "sq"  # Albanian
    SR = "sr"  # Serbian
    SS = "ss"  # Swati
    ST = "st"  # Southern Sotho
    SU = "su"  # Sundanese
    SV = "sv"  # Swedish
    SW = "sw"  # Swahili
    TA = "ta"  # Tamil
    TE = "te"  # Telugu
    TG = "tg"  # Tajik
    TH = "th"  # Thai
    TI = "ti"  # Tigrinya
    TK = "tk"  # Turkmen
    TL = "tl"  # Tagalog
    TN = "tn"  # Tswana
    TO = "to"  # Tongan
    TR = "tr"  # Turkish
    TS = "ts"  # Tsonga
    TT = "tt"  # Tatar
    TW = "tw"  # Twi
    TY = "ty"  # Tahitian
    UG = "ug"  # Uyghur
    UK = "uk"  # Ukrainian
    UR = "ur"  # Urdu
    UZ = "uz"  # Uzbek
    VE = "ve"  # Venda
    VI = "vi"  # Vietnamese
    VO = "vo"  # Volapük
    WA = "wa"  # Walloon
    WO = "wo"  # Wolof
    XH = "xh"  # Xhosa
    YI = "yi"  # Yiddish
    YO = "yo"  # Yoruba
    ZA = "za"  # Zhuang
    ZH = "zh"  # Chinese
    ZU = "zu"  # Zulu

    @property
    def countries(self) -> list[Country]:
        """Countries where this is an official language: Language.VI -> [Country.VN]."""
        from py_common.utils.country import Country  # country.py imports this module

        return [country for country in Country if self in country.languages]
