from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING, Any, Self, overload

from .enums import TOCEnvironment, TOCGameType, TOCTextLocale
from .load_conditions import TOCCondition, TOCAllowLoad, TOCAllowLoadGameType, TOCAllowLoadTextLocale
from .directives import TOC_DIRECTIVES, TOCBoolType, TOCIntValue, TOCUnkValue, TOCListValue, TOCDirectiveSpec, TOCLocalizedDirectiveValue

if TYPE_CHECKING:
    from .toc import TOCFile


# accepted assignment types, one alias per directive value kind.
# these mirror what TOCFile._set_directive/_coerce_scalar actually coerce.

type TOCLocalizedInput = TOCLocalizedDirectiveValue | str | None
type TOCIntListInput = TOCListValue[int] | Sequence[int] | Sequence[str] | int | str | None
type TOCStrListInput = TOCListValue[str] | Sequence[str] | str | None
type TOCBoolInput = TOCBoolType | bool | str | int | None
type TOCIntInput = TOCIntValue | int | str | None
type TOCEnvironmentConditionInput = TOCAllowLoad | TOCEnvironment | Iterable[TOCEnvironment | str] | str | None
type TOCGameTypeConditionInput = TOCAllowLoadGameType | TOCGameType | Iterable[TOCGameType | str] | str | None
type TOCTextLocaleConditionInput = TOCAllowLoadTextLocale | TOCTextLocale | Iterable[TOCTextLocale | str] | str | None

type TOCDirectiveValue = TOCLocalizedDirectiveValue | TOCListValue[Any] | TOCBoolType | TOCIntValue | TOCUnkValue | TOCCondition
type TOCDirectiveInput = TOCDirectiveValue | Sequence[Any] | Iterable[Any] | str | int | bool | None


class TOCDirectiveDescriptor[TGet, TSet]:
    """Asymmetric data descriptor for a directive registered in `TOC_DIRECTIVES`.

    Reads yield the parsed wrapper (`TGet`); writes accept every form
    `TOCFile._set_directive` knows how to coerce (`TSet`). Declaring these in the
    `TOCFile` class body (rather than injecting them from a metaclass) is what
    makes the asymmetry visible to type checkers.
    """

    def __init__(self, name: str) -> None:
        self._name = name

    def __set_name__(self, owner: type, attr: str) -> None:
        if attr != self._name:
            raise TypeError(f"Directive descriptor '{owner.__name__}.{attr}' declares directive '{self._name}'; the attribute and directive names must match.")
        if self._name not in TOC_DIRECTIVES:
            raise KeyError(f"'{self._name}' is not registered in TOC_DIRECTIVES.")

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._name!r})"

    @property
    def Name(self) -> str:
        return self._name

    @property
    def Spec(self) -> TOCDirectiveSpec:
        return TOC_DIRECTIVES[self._name]

    @overload
    def __get__(self, instance: None, owner: type, /) -> Self: ...

    @overload
    def __get__(self, instance: "TOCFile", owner: type, /) -> TGet: ...

    def __get__(self, instance: "TOCFile | None", owner: type, /) -> "Self | TGet":
        if instance is None:
            return self
        return instance._get_directive(self.Spec)

    def __set__(self, instance: "TOCFile", value: TSet, /) -> None:
        instance._set_directive(self.Spec, value)

    def __delete__(self, instance: "TOCFile", /) -> None:
        instance._set_directive(self.Spec, None)


class LocalizedDirective(TOCDirectiveDescriptor[TOCLocalizedDirectiveValue | None, TOCLocalizedInput]): ...


class IntListDirective(TOCDirectiveDescriptor[TOCListValue[int] | None, TOCIntListInput]): ...


class StrListDirective(TOCDirectiveDescriptor[TOCListValue[str] | None, TOCStrListInput]): ...


class BoolDirective(TOCDirectiveDescriptor[TOCBoolType | None, TOCBoolInput]): ...


class IntDirective(TOCDirectiveDescriptor[TOCIntValue | None, TOCIntInput]): ...


class AllowLoadDirective(TOCDirectiveDescriptor[TOCAllowLoad | None, TOCEnvironmentConditionInput]): ...


class AllowLoadGameTypeDirective(TOCDirectiveDescriptor[TOCAllowLoadGameType | None, TOCGameTypeConditionInput]): ...


class AllowLoadTextLocaleDirective(TOCDirectiveDescriptor[TOCAllowLoadTextLocale | None, TOCTextLocaleConditionInput]): ...
