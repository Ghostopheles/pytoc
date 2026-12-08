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
        body = f"[{self.ExportName} " + ", ".join(sorted(str(v) for v in self.Values)) + "]"
        return body + ("\n" if add_newline else "")


@dataclass(frozen=True)
class TOCAllowLoad(TOCCondition):
    Values: frozenset[TOCEnvironment]
    ExportName: str = "AllowLoad"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.Environment in self.Values or TOCEnvironment.Both in self.Values


@dataclass(frozen=True)
class TOCAllowLoadEnvironment(TOCCondition):
    Values: frozenset[TOCEnvironment]
    ExportName: str = "AllowLoadEnvironment"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.Environment in self.Values or TOCEnvironment.Both in self.Values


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
    Values: frozenset[TOCEnvironment]
    ExportName: str = "ExcludeLoadEnvironment"

    def evaluate(self, ctx: TOCEvaluationContext) -> bool:
        return ctx.Environment not in self.Values and TOCEnvironment.Both not in self.Values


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


CONDITION_DIRECTIVES_TO_CLASS = {
    "AllowLoad": TOCAllowLoad,
    "AllowLoadGameType": TOCAllowLoadGameType,
    "AllowLoadEnvironment": TOCAllowLoadEnvironment,
    "AllowLoadTextLocale": TOCAllowLoadTextLocale,
    "ExcludeLoad": TOCExcludeLoad,
    "ExcludeLoadGameType": TOCExcludeLoadGameType,
    "ExcludeLoadEnvironment": TOCExcludeLoadEnvironment,
    "ExcludeLoadTextLocale": TOCExcludeLoadTextLocale,
}
CONDITION_DIRECTIVES_LOWER = {key.lower(): cls for key, cls in CONDITION_DIRECTIVES_TO_CLASS.items()}

# Keyed off each class's `Values: frozenset[<Enum>]` annotation, so a new condition class needs no extra registration.
_CONDITION_VALUE_LOOKUP: dict[type[TOCCondition], dict[str, StrEnum]] = {
    cls: {member.value.lower(): member for member in get_args(cls.__annotations__["Values"])[0]} for cls in CONDITION_DIRECTIVES_TO_CLASS.values()
}


def resolve_condition_value(condition_class: type[TOCCondition], raw: str) -> Any:
    """Case-insensitively maps `raw` to the condition's enum member; unrecognised values are kept as the raw string."""
    return _CONDITION_VALUE_LOOKUP[condition_class].get(raw.lower(), raw)


type TOCConditionKey = frozenset[tuple[type, frozenset[Any]]]


def evaluate_conditions(conditions: Optional[Iterable[TOCCondition]], ctx: TOCEvaluationContext) -> bool:
    """Returns True if every condition passes. An empty or missing list always passes."""
    return all(condition.evaluate(ctx) for condition in conditions or ())


def conditions_key(conditions: Optional[Iterable[TOCCondition]]) -> TOCConditionKey:
    """Order-insensitive identity of a set of conditions, used to tell directive variants apart. Unconditional lines map to an empty key."""
    return frozenset((type(condition), frozenset(condition.Values)) for condition in conditions or ())
