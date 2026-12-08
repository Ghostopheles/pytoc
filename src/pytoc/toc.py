import warnings
from pathlib import Path
from types import MappingProxyType
from collections.abc import Iterable, Mapping
from typing import Any, Optional, Union, get_args, get_origin

from .enums import *
from .file_entry import *
from .parser import *
from .directives import *
from .shared import *
from .descriptors import *
from .utils import StringToBoolean
from .context import TOCEvaluationContext

# explicit public surface; `pytoc/__init__.py` re-exports this wholesale
__all__ = [
    "TOCFile",
    # enums
    "TOCGameType",
    "TOCEnvironment",
    "TOCAddonEnvironment",
    "TOCFamily",
    "TOCTextLocale",
    "TOCRegion",
    "TOCAddonLoadError",
    "TOC_GAME_TYPE_TO_FAMILY",
    "TOC_REGIONAL_TEXT_LOCALES",
    # evaluation
    "TOCEvaluationContext",
    "TOCFileEntry",
    # load conditions
    "TOCCondition",
    "TOCAllowLoad",
    "TOCAllowLoadEnvironment",
    "TOCAllowLoadGameType",
    "TOCAllowLoadTextLocale",
    "TOCExcludeLoad",
    "TOCExcludeLoadEnvironment",
    "TOCExcludeLoadGameType",
    "TOCExcludeLoadTextLocale",
    "TOCBootstrap",
    "TOCLoadIntoEnvironment",
    "TOCConditionKey",
    "CONDITION_DIRECTIVES_TO_CLASS",
    "evaluate_conditions",
    "conditions_key",
    # directive values
    "TOCBoolType",
    "TOCIntValue",
    "TOCListValue",
    "TOCEnumValue",
    "TOCUnkValue",
    "TOCLocalizedDirectiveValue",
    # directive schema
    "TOCDirectiveSpec",
    "TOC_DIRECTIVES",
    "ALIAS_TO_CANONICAL",
    "ALIAS_FUNCTIONS",
    # typed attribute descriptors
    "TOCDirectiveDescriptor",
    "LocalizedDirective",
    "IntListDirective",
    "StrListDirective",
    "BoolDirective",
    "IntDirective",
    "AllowLoadDirective",
    "AllowLoadGameTypeDirective",
    "AllowLoadTextLocaleDirective",
    # accepted assignment types
    "TOCDirectiveValue",
    "TOCDirectiveInput",
    "TOCLocalizedInput",
    "TOCIntListInput",
    "TOCStrListInput",
    "TOCBoolInput",
    "TOCIntInput",
    "TOCEnvironmentConditionInput",
    "TOCGameTypeConditionInput",
    "TOCTextLocaleConditionInput",
    # AST nodes
    "TOCAST",
    "TOCLineNode",
    "TOCEmptyLine",
    "TOCCommentLine",
    "TOCFileEntryLine",
    "TOCDirectiveLine",
    "TOCUnrecognizedLine",
    # constants / helpers
    "PYTOC_DEFAULT_LOCALE",
    "PYTOC_DIRECTIVE_PREFIX",
    "PYTOC_CLIENT_MAX_LINE_LENGTH",
    "StringToBoolean",
]


def _build_directive_raw(raw_name: str, locale: Optional[Union[TOCTextLocale, str]], value_str: str, conditions_raw: str = "") -> str:
    if locale is not None:
        loc_str = locale.name if isinstance(locale, TOCTextLocale) else str(locale)
        suffix = f"-{loc_str}"
    else:
        suffix = ""
    value_str = value_str.removesuffix("\n")
    if conditions_raw:
        value_str = f"{value_str} {conditions_raw}"
    return f"{PYTOC_DIRECTIVE_PREFIX} {raw_name}{suffix}: {value_str}\n"


def _export_conditions(conditions: Optional[Iterable[TOCCondition]]) -> str:
    return " ".join(condition.export(add_newline=False) for condition in conditions or ())


def _rewrite_node(node: TOCDirectiveLine, value: Any, text: Optional[str] = None) -> None:
    node.Value = value
    node.RawText = _build_directive_raw(node.RawName, node.Locale, _value_to_str(value) if text is None else text, node.ConditionsRaw)


def _node_selected(node: TOCDirectiveLine, key: TOCConditionKey, ctx: Optional[TOCEvaluationContext]) -> bool:
    """With a context, selects every line whose conditions pass; without one, selects only the variant whose conditions match `key`."""
    if ctx is not None:
        return node.should_load(ctx)
    return conditions_key(node.Conditions) == key


def _value_to_str(value: Any) -> str:
    if isinstance(value, TOCListValue):
        return ", ".join(str(v) for v in value.Value)
    if isinstance(value, (TOCBoolType, TOCIntValue)):
        return str(value.Value)
    if isinstance(value, TOCEnumValue):
        return str(value.Value)
    if isinstance(value, TOCCondition):
        return ", ".join(str(v) for v in value.Values)
    if isinstance(value, TOCLocalizedDirectiveValue):
        return value.get_translation(PYTOC_DEFAULT_LOCALE) or ""
    if isinstance(value, TOCUnkValue):
        return value.Value
    if isinstance(value, (list, tuple, set, frozenset)):
        return ", ".join(str(v) for v in value)
    return str(value)


def _normalize_locale_key(loc) -> Optional[TOCTextLocale]:
    if loc is None:
        return None
    if isinstance(loc, TOCTextLocale):
        return loc
    if isinstance(loc, str) and loc in TOCTextLocale.__members__:
        return TOCTextLocale[loc]
    return None


class _BoundLocalizedValue(TOCLocalizedDirectiveValue):
    """A `TOCLocalizedDirectiveValue` whose `set_translation` writes back through to the `TOCFile` it came from.

    `TOCFile._get_directive` rebuilds the aggregate on every access, so without this
    binding `toc.Title.set_translation(...)` would mutate a throwaway object.
    """

    _Owner: Optional["TOCFile"] = None
    _Canonical: str = ""

    def bind(self, owner: "TOCFile", canonical: str) -> None:
        self._Owner = owner
        self._Canonical = canonical

    def set_translation(self, locale, text):
        super().set_translation(locale, text)
        if self._Owner is None:
            return
        key = _normalize_locale_key(locale) or PYTOC_DEFAULT_LOCALE
        self._Owner.set_translation(self._Canonical, key, self.Localizations[key])


class TOCFile:
    Interface = IntListDirective("Interface")
    Title = LocalizedDirective("Title")
    Author = LocalizedDirective("Author")
    Version = LocalizedDirective("Version")
    Notes = LocalizedDirective("Notes")
    Group = LocalizedDirective("Group")
    Category = LocalizedDirective("Category")
    SavedVariables = StrListDirective("SavedVariables")
    SavedVariablesPerCharacter = StrListDirective("SavedVariablesPerCharacter")
    SavedVariablesMachine = StrListDirective("SavedVariablesMachine")
    IconTexture = LocalizedDirective("IconTexture")
    IconAtlas = LocalizedDirective("IconAtlas")
    AddonCompartmentFunc = LocalizedDirective("AddonCompartmentFunc")
    AddonCompartmentFuncOnEnter = LocalizedDirective("AddonCompartmentFuncOnEnter")
    AddonCompartmentFuncOnLeave = LocalizedDirective("AddonCompartmentFuncOnLeave")
    LoadOnDemand = BoolDirective("LoadOnDemand")
    LoadFirst = BoolDirective("LoadFirst")
    LoadWith = StrListDirective("LoadWith")
    LoadManagers = StrListDirective("LoadManagers")
    Dependencies = StrListDirective("Dependencies")
    OptionalDeps = StrListDirective("OptionalDeps")
    DefaultState = BoolDirective("DefaultState")
    OnlyBetaAndPTR = BoolDirective("OnlyBetaAndPTR")
    LoadSavedVariablesFirst = BoolDirective("LoadSavedVariablesFirst")
    AllowLoad = AllowLoadDirective("AllowLoad")
    AllowLoadGameType = AllowLoadGameTypeDirective("AllowLoadGameType")
    AllowLoadTextLocale = AllowLoadTextLocaleDirective("AllowLoadTextLocale")
    UseSecureEnvironment = BoolDirective("UseSecureEnvironment")
    AllowAddOnTableAccess = BoolDirective("AllowAddOnTableAccess")
    PrivateSavedVariables = BoolDirective("PrivateSavedVariables")
    BindingsFile = LocalizedDirective("BindingsFile")

    def __init__(self, file_path: Optional[Union[str, Path]] = None):
        self._AST: TOCAST = TOCAST.empty()
        if file_path is not None:
            self.load_file(file_path)

    def __repr__(self):
        return f"TOCFile(lines={len(self._AST.Lines)})"

    def _is_own_attribute(self, name: str) -> bool:
        return name.startswith("_") or isinstance(getattr(type(self), name, None), (TOCDirectiveDescriptor, property))

    @staticmethod
    def _reject_near_miss(name: str) -> None:
        """Raises if `name` is a misspelling of a known directive, so casing slips don't silently write a junk directive line."""
        canonical = ALIAS_TO_CANONICAL.get(name.lower())
        if canonical is None or canonical == name:
            return
        if name in (TOC_DIRECTIVES[canonical].Aliases or ()):
            return
        raise AttributeError(f"'{name}' is not a directive; did you mean '{canonical}'?")

    def __getattr__(self, name: str) -> Any:
        # only reached when normal lookup fails, so descriptors and properties never land here
        if name.startswith("_"):
            raise AttributeError(name)
        value = self.get_directive(name)
        if value is None:
            raise AttributeError(f"'{type(self).__name__}' object has no directive '{name}'")
        return value

    def __setattr__(self, name: str, value: TOCDirectiveInput) -> None:
        if self._is_own_attribute(name):
            object.__setattr__(self, name, value)
            return
        self._reject_near_miss(name)
        self.set_directive(name, value)

    def __delattr__(self, name: str) -> None:
        if self._is_own_attribute(name):
            object.__delattr__(self, name)
            return
        self._reject_near_miss(name)
        self.remove_directive(name)

    def _iter_directive_nodes(self, canonical: str):
        for i, n in enumerate(self._AST.Lines):
            if isinstance(n, TOCDirectiveLine) and not n.IsExtendedDirective and n.CanonicalName == canonical:
                yield i, n

    def _directive_section_end_idx(self) -> int:
        last_directive = -1
        first_file = None
        for i, n in enumerate(self._AST.Lines):
            if isinstance(n, TOCDirectiveLine):
                last_directive = i
            elif isinstance(n, TOCFileEntryLine) and first_file is None:
                first_file = i
        if last_directive >= 0:
            return last_directive + 1
        if first_file is not None:
            return first_file
        return len(self._AST.Lines)

    def _iter_named_directive_nodes(self, canonical: str, locale: Optional[TOCTextLocale] = None):
        """Yields every directive node for `canonical` with an exactly matching locale suffix, extended directives included."""
        for i, n in enumerate(self._AST.Lines):
            if isinstance(n, TOCDirectiveLine) and n.CanonicalName == canonical and _normalize_locale_key(n.Locale) == locale:
                yield i, n

    def _iter_localized_nodes(self, canonical: str):
        """Yields every directive node for `canonical` alongside its effective locale, treating an absent suffix as the default locale."""
        for i, n in enumerate(self._AST.Lines):
            if isinstance(n, TOCDirectiveLine) and n.CanonicalName == canonical:
                yield i, n, (_normalize_locale_key(n.Locale) or PYTOC_DEFAULT_LOCALE)

    def _insertion_idx_for_directive(self, canonical: str) -> int:
        last = -1
        for i, n in enumerate(self._AST.Lines):
            if isinstance(n, TOCDirectiveLine) and n.CanonicalName == canonical:
                last = i
        if last >= 0:
            return last + 1
        return self._directive_section_end_idx()

    def _make_directive_node(
        self,
        canonical: str,
        raw_name: str,
        locale: Optional[TOCTextLocale],
        value: Any,
        is_extended: bool = False,
        conditions: Optional[Iterable[TOCCondition]] = None,
    ) -> TOCDirectiveLine:
        condition_list = list(conditions) if conditions else None
        conditions_raw = _export_conditions(condition_list)
        raw = _build_directive_raw(raw_name, locale, _value_to_str(value), conditions_raw)
        return TOCDirectiveLine(
            LineNumber=0,
            RawText=raw,
            CanonicalName=canonical,
            RawName=raw_name,
            Locale=locale,
            Value=value,
            IsExtendedDirective=is_extended,
            Conditions=condition_list,
            ConditionsRaw=conditions_raw,
        )

    def _remove_indices(self, indices):
        for i in sorted(indices, reverse=True):
            del self._AST.Lines[i]

    def _get_directive(self, spec: TOCDirectiveSpec, ctx: Optional[TOCEvaluationContext] = None) -> Any:
        """Reads a known directive. Without `ctx` only unconditional lines count; with it, every line whose conditions pass does.

        Repeated lines follow the client: list directives accumulate, everything else takes the last line.
        """
        unconditional = conditions_key(None)
        nodes = [(i, n) for i, n in self._iter_directive_nodes(spec.Name) if _node_selected(n, unconditional, ctx)]
        if not nodes:
            return None

        if spec.CanBeLocalized:
            agg = _BoundLocalizedValue.__new__(_BoundLocalizedValue)
            agg.Raw = nodes[0][1].RawText
            agg.Localizations = {}
            for _, n in nodes:
                loc = _normalize_locale_key(n.Locale) or PYTOC_DEFAULT_LOCALE
                if isinstance(n.Value, TOCLocalizedDirectiveValue):
                    text = n.Value.get_translation(PYTOC_DEFAULT_LOCALE)
                else:
                    text = _value_to_str(n.Value)
                if text is not None:
                    agg.Localizations[loc] = text
            # a context-resolved read can mix variants, so writing back through it would be ambiguous
            if ctx is None:
                agg.bind(self, spec.Name)
            return agg

        if get_origin(spec.ValueType) is TOCListValue:
            (lt,) = get_args(spec.ValueType)
            all_values = []
            raws = []
            for _, n in nodes:
                if isinstance(n.Value, TOCListValue):
                    all_values.extend(n.Value.Value)
                    raws.append(n.Value.Raw)
                else:
                    all_values.append(n.Value)
                    raws.append(str(n.Value))
            return TOCListValue[lt](", ".join(r.rstrip("\n") for r in raws), all_values)

        return nodes[-1][1].Value

    def _coerce_scalar(self, spec: TOCDirectiveSpec, value: Any) -> Any:
        vt = spec.ValueType
        if vt is TOCBoolType and not isinstance(value, TOCBoolType):
            if isinstance(value, str):
                return TOCBoolType(value, StringToBoolean(value))
            return TOCBoolType(str(int(bool(value))), bool(value))
        if vt is TOCIntValue and not isinstance(value, TOCIntValue):
            raw: Any = value
            return TOCIntValue(str(raw), int(raw))
        if isinstance(vt, type) and issubclass(vt, TOCCondition) and not isinstance(value, TOCCondition):
            condition: Any = vt
            # str covers the StrEnum members too, and must be tested before the general Iterable case
            if isinstance(value, str):
                return condition(frozenset([value]))
            if isinstance(value, Iterable):
                return condition(frozenset(value))
        return value

    def _set_directive(self, spec: TOCDirectiveSpec, value: Any, conditions: Optional[Iterable[TOCCondition]] = None):
        """Writes one variant of a known directive: the lines whose conditions equal `conditions` (None meaning unconditional). Other variants are untouched."""
        conditions = list(conditions) if conditions else None
        key = conditions_key(conditions)
        existing = [(i, n) for i, n in self._iter_directive_nodes(spec.Name) if _node_selected(n, key, None)]
        canonical = spec.Name

        if value is None:
            self._remove_indices([i for i, _ in existing])
            return

        if spec.CanBeLocalized:
            if isinstance(value, str):
                value = TOCLocalizedDirectiveValue(value)
            elif not isinstance(value, TOCLocalizedDirectiveValue):
                value = TOCLocalizedDirectiveValue(str(value))

            existing_by_locale: dict[TOCTextLocale, list] = {}
            for i, n in existing:
                key = _normalize_locale_key(n.Locale) or PYTOC_DEFAULT_LOCALE
                existing_by_locale.setdefault(key, []).append((i, n))

            new_locales = set(value.Localizations.keys())

            for loc, text in value.Localizations.items():
                if loc in existing_by_locale:
                    for _, n in existing_by_locale[loc]:
                        _rewrite_node(n, TOCLocalizedDirectiveValue(text), text)
                else:
                    line_locale = None if loc == PYTOC_DEFAULT_LOCALE else loc
                    new_node = self._make_directive_node(canonical, canonical, line_locale, TOCLocalizedDirectiveValue(text), conditions=conditions)
                    self._AST.Lines.insert(self._insertion_idx_for_directive(canonical), new_node)

            obsolete = []
            for loc, lst in existing_by_locale.items():
                if loc not in new_locales:
                    obsolete.extend(i for i, _ in lst)
            self._remove_indices(obsolete)
            return

        if get_origin(spec.ValueType) is TOCListValue:
            (lt,) = get_args(spec.ValueType)
            if isinstance(value, TOCListValue):
                items = list(value.Value)
            elif isinstance(value, (list, tuple)):
                items = list(value)
            elif isinstance(value, str):
                items = [v.strip() for v in value.split(",") if v.strip()]
            else:
                items = [value]

            converted = []
            for v in items:
                if isinstance(v, lt):
                    converted.append(v)
                elif isinstance(v, str) and lt is int:
                    converted.append(int(v))
                else:
                    converted.append(lt(v))

            new_lv = TOCListValue[lt](", ".join(str(v) for v in converted), converted)

            self._write_single_variant(canonical, existing, new_lv, conditions)
            return

        self._write_single_variant(canonical, existing, self._coerce_scalar(spec, value), conditions)

    def _write_single_variant(
        self,
        canonical: str,
        existing: list[tuple[int, TOCDirectiveLine]],
        value: Any,
        conditions: Optional[Iterable[TOCCondition]],
    ) -> None:
        """Rewrites the first line of a variant in place and drops its duplicates, or inserts the variant if it isn't present yet."""
        if existing:
            _, first = existing[0]
            _rewrite_node(first, value)
            self._remove_indices([i for i, _ in existing[1:]])
            return
        node = self._make_directive_node(canonical, canonical, None, value, conditions=conditions)
        self._AST.Lines.insert(self._insertion_idx_for_directive(canonical), node)

    @property
    def Files(self) -> list[TOCFileEntryLine]:
        return [n for n in self._AST.Lines if isinstance(n, TOCFileEntryLine)]

    @property
    def Comments(self) -> list[TOCCommentLine]:
        return [n for n in self._AST.Lines if isinstance(n, TOCCommentLine)]

    @property
    def ExtendedDirectives(self) -> Mapping[str, str]:
        """Read-only snapshot of the unconditional `X-` prefixed directives. Use `set_directive` to write one."""
        out: dict[str, str] = {}
        for n in self._AST.Lines:
            if isinstance(n, TOCDirectiveLine) and n.IsExtendedDirective and not n.Conditions:
                if isinstance(n.Value, TOCLocalizedDirectiveValue):
                    text = n.Value.get_translation(PYTOC_DEFAULT_LOCALE) or ""
                else:
                    text = _value_to_str(n.Value)
                out.setdefault(n.RawName, text)
        return MappingProxyType(out)

    @property
    def UnknownDirectives(self) -> Mapping[str, TOCUnkValue]:
        """Read-only snapshot of the unconditional directives that aren't in `TOC_DIRECTIVES`. Use `set_directive` to write one."""
        out: dict[str, TOCUnkValue] = {}
        for n in self._AST.Lines:
            if isinstance(n, TOCDirectiveLine) and not n.IsExtendedDirective and not n.Conditions and isinstance(n.Value, TOCUnkValue):
                out.setdefault(n.CanonicalName, n.Value)
        return MappingProxyType(out)

    def get_directive(self, name: str, ctx: Optional[TOCEvaluationContext] = None) -> Any:
        """Reads any directive by name, including `X-` prefixed, unknown, and locale-suffixed ones. Returns None if absent.

        Without `ctx` only lines with no load conditions are read. With `ctx`, the value
        is resolved the way the client would for that context: lines whose conditions
        fail are skipped, list directives accumulate, and otherwise the last line wins.
        """
        canonical, _, locale = resolve_directive_name_and_locale(name)
        spec = TOC_DIRECTIVES.get(canonical)
        if spec is not None:
            if locale is not None and spec.CanBeLocalized:
                return self.get_translation(canonical, locale, ctx)
            return self._get_directive(spec, ctx)
        unconditional = conditions_key(None)
        selected = [n for _, n in self._iter_named_directive_nodes(canonical, locale) if _node_selected(n, unconditional, ctx)]
        return selected[-1].Value if selected else None

    def get_directive_variants(self, name: str) -> list[TOCDirectiveLine]:
        """Returns every line for a directive in file order, conditional ones included. Inspect each line's `Conditions` to tell them apart."""
        canonical, _, locale = resolve_directive_name_and_locale(name)
        spec = TOC_DIRECTIVES.get(canonical)
        if spec is not None and not (locale is not None and spec.CanBeLocalized):
            return [n for _, n in self._iter_directive_nodes(canonical)]
        return [n for _, n in self._iter_named_directive_nodes(canonical, locale)]

    def set_directive(self, name: str, value: TOCDirectiveInput, conditions: Optional[Iterable[TOCCondition]] = None) -> None:
        """Writes any directive by name. Accepts names that aren't valid Python identifiers, e.g. `X-Website` or `Title-deDE`.

        Passing None removes the directive. Known directives route through the same
        coercion as the typed attributes; everything else is written verbatim.

        Only the variant whose load conditions equal `conditions` is written (None means
        the unconditional line); lines with other conditions are left alone. A new
        variant is inserted after the directive's existing lines.
        """
        conditions = list(conditions) if conditions else None
        canonical, base, locale = resolve_directive_name_and_locale(name)
        spec = TOC_DIRECTIVES.get(canonical)
        if spec is not None:
            if locale is not None and spec.CanBeLocalized:
                self.set_translation(canonical, locale, None if value is None else _value_to_str(value), conditions)
                return
            self._set_directive(spec, value, conditions)
            return

        key = conditions_key(conditions)
        existing = [(i, n) for i, n in self._iter_named_directive_nodes(canonical, locale) if _node_selected(n, key, None)]
        if value is None:
            self._remove_indices([i for i, _ in existing])
            return

        is_extended = is_extended_directive(canonical)
        text = _value_to_str(value)
        if is_extended:
            parsed: Any = TOCLocalizedDirectiveValue(text)
            if locale is not None:
                parsed.set_translation(locale, text)
        else:
            parsed = TOCUnkValue(text, text)

        if existing:
            _, first = existing[0]
            _rewrite_node(first, parsed, text)
            self._remove_indices([i for i, _ in existing[1:]])
            return

        node = self._make_directive_node(canonical, base, locale, parsed, is_extended=is_extended, conditions=conditions)
        self._AST.Lines.insert(self._insertion_idx_for_directive(canonical), node)

    def remove_directive(self, name: str, conditions: Optional[Iterable[TOCCondition]] = None, all_variants: bool = False) -> None:
        """Removes a directive by name. A no-op if it isn't present.

        Removes only the variant matching `conditions` (None means the unconditional
        line), unless `all_variants` is set, in which case every line for it goes.
        """
        if not all_variants:
            self.set_directive(name, None, conditions)
            return
        canonical, _, locale = resolve_directive_name_and_locale(name)
        spec = TOC_DIRECTIVES.get(canonical)
        if spec is not None and not (locale is not None and spec.CanBeLocalized):
            self._remove_indices([i for i, _ in self._iter_directive_nodes(canonical)])
        elif spec is not None:
            self._remove_indices([i for i, _, node_locale in self._iter_localized_nodes(canonical) if node_locale == locale])
        else:
            self._remove_indices([i for i, _ in self._iter_named_directive_nodes(canonical, locale)])

    def get_translation(self, name: str, locale: Union[TOCTextLocale, str], ctx: Optional[TOCEvaluationContext] = None) -> Optional[str]:
        """Reads a single locale of a localizable directive. Returns None if that locale isn't set.

        `ctx` selects lines the same way as in `get_directive`.
        """
        key = _normalize_locale_key(locale)
        if key is None:
            raise ValueError(f"Unknown text locale: {locale!r}")
        canonical, _, _ = resolve_directive_name_and_locale(name)
        unconditional = conditions_key(None)
        selected = [n for _, n, node_locale in self._iter_localized_nodes(canonical) if node_locale == key and _node_selected(n, unconditional, ctx)]
        if not selected:
            return None
        node = selected[-1]
        if isinstance(node.Value, TOCLocalizedDirectiveValue):
            return node.Value.get_translation(PYTOC_DEFAULT_LOCALE)
        return _value_to_str(node.Value)

    def set_translation(
        self,
        name: str,
        locale: Union[TOCTextLocale, str],
        text: Optional[str],
        conditions: Optional[Iterable[TOCCondition]] = None,
    ) -> None:
        """Writes a single locale of a localizable directive, leaving the other locales alone. Passing None removes just that locale.

        Only the variant matching `conditions` is touched, as in `set_directive`.
        """
        key = _normalize_locale_key(locale)
        if key is None:
            raise ValueError(f"Unknown text locale: {locale!r}")

        conditions = list(conditions) if conditions else None
        variant = conditions_key(conditions)
        canonical, base, _ = resolve_directive_name_and_locale(name)
        nodes = list(self._iter_localized_nodes(canonical))
        matches = [(i, n) for i, n, node_locale in nodes if node_locale == key and _node_selected(n, variant, None)]

        if text is None:
            self._remove_indices([i for i, _ in matches])
            return

        if matches:
            for _, node in matches:
                _rewrite_node(node, TOCLocalizedDirectiveValue(text), text)
            return

        # reuse a sibling's raw name so an aliased or differently-cased spelling in the source file survives
        raw_name = nodes[0][1].RawName if nodes else base
        line_locale = None if key == PYTOC_DEFAULT_LOCALE else key
        node = self._make_directive_node(
            canonical,
            raw_name,
            line_locale,
            TOCLocalizedDirectiveValue(text),
            is_extended=is_extended_directive(canonical),
            conditions=conditions,
        )
        self._AST.Lines.insert(self._insertion_idx_for_directive(canonical), node)

    def load_file(self, file_path: Union[str, Path]):
        if not isinstance(file_path, Path):
            file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"TOC file does not exist at the given path: '{file_path}'")
        with open(file_path, encoding="utf-8") as f:
            lines = f.readlines()
        self._AST = TOCAST.from_lines(lines)

    def export(self, export_path: Union[str, Path], overwrite: bool = False):
        if not isinstance(export_path, Path):
            export_path = Path(export_path)
        if export_path.exists() and not overwrite:
            raise FileExistsError(f"File already exists at '{export_path}'. Pass overwrite=True to replace it.")
        for node in self._AST.Lines:
            line_text = node.RawText.rstrip("\n")
            if len(line_text) > PYTOC_CLIENT_MAX_LINE_LENGTH:
                warnings.warn(
                    f"Line {node.LineNumber + 1} exceeds {PYTOC_CLIENT_MAX_LINE_LENGTH} characters ({len(line_text)} chars). The WoW client will not read more than {PYTOC_CLIENT_MAX_LINE_LENGTH} characters per line.",
                    UserWarning,
                    stacklevel=2,
                )
        text = "".join(n.RawText for n in self._AST.Lines)
        with open(export_path, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def get_all_addon_file_names(self) -> list[str]:
        return [n.FileEntry.export() for n in self.Files]

    def get_raw_files(self) -> list[str]:
        return [n.FileEntry.RawFilePath for n in self.Files]

    def add_file(self, file_path: str):
        if not file_path.endswith("\n"):
            file_path = file_path + "\n"
        node = parse_file_line(0, file_path)
        self._AST.Lines.append(node)

    def remove_file(self, index: int):
        ast_indices = [i for i, n in enumerate(self._AST.Lines) if isinstance(n, TOCFileEntryLine)]
        del self._AST.Lines[ast_indices[index]]

    def update_file_path(self, index: int, new_path: str):
        ast_indices = [i for i, n in enumerate(self._AST.Lines) if isinstance(n, TOCFileEntryLine)]
        if not new_path.endswith("\n"):
            new_path = new_path + "\n"
        self._AST.Lines[ast_indices[index]] = parse_file_line(0, new_path)

    def add_empty_line(self):
        self._AST.Lines.append(TOCEmptyLine(0, "\n"))

    def add_dependency(self, dep_name: str, required: bool = False):
        current = self.Dependencies if required else self.OptionalDeps
        new_values = [*current.Value, dep_name] if current is not None else [dep_name]
        new_lv = TOCListValue[str](", ".join(new_values), new_values)
        if required:
            self.Dependencies = new_lv
        else:
            self.OptionalDeps = new_lv

    def can_load_addon(self, context: TOCEvaluationContext) -> tuple[bool, TOCAddonLoadError]:
        deps = self.get_directive("Dependencies", context)
        if deps is not None and len(deps) > 0:
            for dep in deps:
                if not context.is_addon_loaded(dep):
                    return False, TOCAddonLoadError.MissingDependency

        allow_load = self.get_directive("AllowLoad", context)
        if allow_load is not None and not allow_load.evaluate(context):
            return False, TOCAddonLoadError.WrongEnvironment
        allow_load_game_type = self.get_directive("AllowLoadGameType", context)
        if allow_load_game_type is not None and not allow_load_game_type.evaluate(context):
            return False, TOCAddonLoadError.WrongGameType
        allow_load_text_locale = self.get_directive("AllowLoadTextLocale", context)
        if allow_load_text_locale is not None and not allow_load_text_locale.evaluate(context):
            return False, TOCAddonLoadError.WrongTextLocale

        return True, TOCAddonLoadError.Success
