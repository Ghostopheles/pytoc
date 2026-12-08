import re

from enum import StrEnum
from typing import Any, Optional, get_args
from dataclasses import dataclass
from abc import ABC, abstractmethod
from collections.abc import Iterable

from .enums import *
from .context import TOCEvaluationContext

# TOC conditions


class TOCCondition(ABC):
    Values: frozenset[Any]
    ExportName: str

    @abstractmethod
    def evaluate(self, ctx: TOCEvaluationContext) -> bool: ...

    def export(self, add_newline: bool = True) -> str:
        if self.Values:
            body = f"[{self.ExportName} " + ", ".join(sorted(str(v) for v in self.Values)) + "]"
        else:
            body = f"[{self.ExportName}]"
        return body + ("\n" if add_newline else "")


@dataclass(frozen=True)
class TOCAllowLoad(TOCCondition):
    Values: frozenset[TOCEnvironment]
    ExportName: str = "AllowLoad"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.Environment in self.Values or TOCEnvironment.Both in self.Values


@dataclass(frozen=True)
class TOCAllowLoadEnvironment(TOCCondition):
    Values: frozenset[TOCAddonEnvironment]
    ExportName: str = "AllowLoadEnvironment"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.AddonEnvironment in self.Values


@dataclass(frozen=True)
class TOCAllowLoadGameType(TOCCondition):
    Values: frozenset[TOCGameType]
    ExportName: str = "AllowLoadGameType"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.GameType in self.Values


@dataclass(frozen=True)
class TOCAllowLoadTextLocale(TOCCondition):
    Values: frozenset[TOCTextLocale]
    ExportName: str = "AllowLoadTextLocale"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.TextLocale in self.Values


# inverse conditions (why? because)


@dataclass(frozen=True)
class TOCExcludeLoad(TOCCondition):
    Values: frozenset[TOCEnvironment]
    ExportName: str = "ExcludeLoad"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.Environment not in self.Values and TOCEnvironment.Both not in self.Values


@dataclass(frozen=True)
class TOCExcludeLoadEnvironment(TOCCondition):
    Values: frozenset[TOCAddonEnvironment]
    ExportName: str = "ExcludeLoadEnvironment"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.AddonEnvironment not in self.Values


@dataclass(frozen=True)
class TOCExcludeLoadGameType(TOCCondition):
    Values: frozenset[TOCGameType]
    ExportName: str = "ExcludeLoadGameType"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.GameType not in self.Values


@dataclass(frozen=True)
class TOCExcludeLoadTextLocale(TOCCondition):
    Values: frozenset[TOCTextLocale]
    ExportName: str = "ExcludeLoadTextLocale"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.TextLocale not in self.Values


# argumentless flag; it never gates loading, so it always passes
@dataclass(frozen=True)
class TOCBootstrap(TOCCondition):
    Values: frozenset[str] = frozenset()
    ExportName: str = "Bootstrap"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return True


# picks which addon environment a file is loaded into rather than whether it loads, so it always passes
@dataclass(frozen=True)
class TOCLoadIntoEnvironment(TOCCondition):
    Values: frozenset[TOCAddonEnvironment]
    ExportName: str = "LoadIntoEnvironment"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return True


CONDITION_DIRECTIVES_TO_CLASS = {
    "AllowLoad": TOCAllowLoad,
    "AllowLoadGameType": TOCAllowLoadGameType,
    "AllowLoadEnvironment": TOCAllowLoadEnvironment,
    "AllowLoadTextLocale": TOCAllowLoadTextLocale,
    "ExcludeLoad": TOCExcludeLoad,
    "ExcludeLoadGameType": TOCExcludeLoadGameType,
    "ExcludeLoadEnvironment": TOCExcludeLoadEnvironment,
    "ExcludeLoadTextLocale": TOCExcludeLoadTextLocale,
    "Bootstrap": TOCBootstrap,
    "LoadIntoEnvironment": TOCLoadIntoEnvironment,
}
CONDITION_DIRECTIVES_LOWER = {key.lower(): cls for key, cls in CONDITION_DIRECTIVES_TO_CLASS.items()}


def _value_lookup(cls: type[TOCCondition]) -> dict[str, StrEnum]:
    value_type = get_args(cls.__annotations__["Values"])[0]
    if not (isinstance(value_type, type) and issubclass(value_type, StrEnum)):
        return {}
    return {member.value.lower(): member for member in value_type}


# Keyed off each class's `Values: frozenset[<Enum>]` annotation, so a new condition class needs no extra registration.
_CONDITION_VALUE_LOOKUP: dict[type[TOCCondition], dict[str, StrEnum]] = {cls: _value_lookup(cls) for cls in CONDITION_DIRECTIVES_TO_CLASS.values()}


def resolve_condition_value(condition_class: type[TOCCondition], raw: str) -> Any:
    """Case-insensitively maps `raw` to the condition's enum member; unrecognised values are kept as the raw string."""
    return _CONDITION_VALUE_LOOKUP[condition_class].get(raw.lower(), raw)


def split_condition_values(text: str) -> list[str]:
    """Splits a condition's value list. Commas and whitespace both separate values, as Blizzard's own TOCs use both."""
    return [v for v in re.split(r"[\s,]+", text) if v]


type TOCConditionKey = frozenset[tuple[type, frozenset[Any]]]


def evaluate_conditions(conditions: Optional[Iterable[TOCCondition]], ctx: TOCEvaluationContext) -> bool:
    """Returns True if every condition passes. An empty or missing list always passes."""
    return all(condition.evaluate(ctx) for condition in conditions or ())


def conditions_key(conditions: Optional[Iterable[TOCCondition]]) -> TOCConditionKey:
    """Order-insensitive identity of a set of conditions, used to tell directive variants apart. Unconditional lines map to an empty key."""
    return frozenset((type(condition), frozenset(condition.Values)) for condition in conditions or ())
