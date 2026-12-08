from enum import StrEnum, Enum


class TOCGameType(StrEnum):
    Standard = "standard"
    Mainline = "mainline"
    Wowhack = "wowhack"
    Wowlabs = "wowlabs"
    Plunderstorm = "plunderstorm"
    Forever = "forever"
    Camelot = "camelot"
    Classic = "classic"
    Vanilla = "vanilla"
    TBC = "tbc"
    Wrath = "wrath"
    Cata = "cata"
    Mists = "mists"


class TOCEnvironment(StrEnum):
    Game = "Game"
    Glue = "Glue"
    Both = "Both"


class TOCAddonEnvironment(StrEnum):
    Global = "Global"
    Secure = "Secure"


class TOCFamily(StrEnum):
    Mainline = "Mainline"
    Classic = "Classic"


class TOCTextLocale(StrEnum):
    enUS = "enUS"
    enGB = "enGB"
    enTW = "enTW"
    zhTW = "zhTW"
    esES = "esES"
    ruRU = "ruRU"
    koKR = "koKR"
    ptPT = "ptPT"
    esMX = "esMX"
    itIT = "itIT"
    deDE = "deDE"
    frFR = "frFR"
    enCN = "enCN"
    zhCN = "zhCN"
    ptBR = "ptBR"


class TOCRegion(StrEnum):
    NA = "NA"
    EU = "EU"
    KR = "KR"
    TW = "TW"
    CN = "CN"


# only the pairs confirmed by warcraft.wiki.gg; anything unlisted expands to the client's TextLocale
TOC_REGIONAL_TEXT_LOCALES: dict[TOCRegion, dict[TOCTextLocale, TOCTextLocale]] = {
    TOCRegion.EU: {
        TOCTextLocale.enUS: TOCTextLocale.enGB,
        TOCTextLocale.ptBR: TOCTextLocale.ptPT,
    },
    TOCRegion.NA: {
        TOCTextLocale.enGB: TOCTextLocale.enUS,
        TOCTextLocale.ptPT: TOCTextLocale.ptBR,
    },
}


TOC_GAME_TYPE_TO_FAMILY = {
    TOCGameType.Standard: TOCFamily.Mainline,
    TOCGameType.Mainline: TOCFamily.Mainline,
    TOCGameType.Wowhack: TOCFamily.Mainline,
    TOCGameType.Wowlabs: TOCFamily.Mainline,
    TOCGameType.Plunderstorm: TOCFamily.Mainline,
    TOCGameType.Forever: TOCFamily.Mainline,
    TOCGameType.Camelot: TOCFamily.Mainline,
    TOCGameType.Classic: TOCFamily.Classic,
    TOCGameType.Vanilla: TOCFamily.Classic,
    TOCGameType.TBC: TOCFamily.Classic,
    TOCGameType.Wrath: TOCFamily.Classic,
    TOCGameType.Cata: TOCFamily.Classic,
    TOCGameType.Mists: TOCFamily.Classic,
}


class TOCAddonLoadError(Enum):
    Success = 1
    WrongGameType = 2
    WrongEnvironment = 3
    WrongTextLocale = 4
    MissingDependency = 5
