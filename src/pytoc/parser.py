import re
import warnings

from dataclasses import dataclass
from typing import Optional, Any, get_args, get_origin

from .shared import *
from .enums import *
from .file_entry import *
from .directives import *

FILE_CONDITION_VARIABLE_PATTERN = re.compile(r"\[([^\]]+)\]")
INLINE_CONDITION_PATTERN = re.compile(r"\[\s*([A-Za-z]+)(?:\s+([^\]]*))?\]")


class TOCLineNode:
    LineNumber: int
    RawText: str
    AllowDuplicates: bool = True


@dataclass
class TOCEmptyLine(TOCLineNode):
    LineNumber: int
    RawText: str


@dataclass
class TOCCommentLine(TOCLineNode):
    LineNumber: int
    RawText: str
    Value: str


@dataclass
class TOCFileEntryLine(TOCLineNode):
    LineNumber: int
    RawText: str
    FileEntry: TOCFileEntry


@dataclass
class TOCUnrecognizedLine(TOCLineNode):
    LineNumber: int
    RawText: str


@dataclass
class TOCDirectiveLine(TOCLineNode):
    LineNumber: int
    RawText: str
    CanonicalName: str
    RawName: str
    Locale: Optional[TOCTextLocale]
    Value: Any
    ExtendedName: Optional[str] = None
    IsExtendedDirective: bool = False
    AllowDuplicates: bool = True
    Conditions: Optional[list[TOCCondition]] = None
    # the condition blocks as written in the source, re-emitted verbatim when the value is rewritten
    ConditionsRaw: str = ""

    def should_load(self, ctx: TOCEvaluationContext) -> bool:
        return evaluate_conditions(self.Conditions, ctx)


# abstract syntax tree pog


def cleanup_text(text: str) -> str:
    """Strips whitespace and removes trailing newlines from the provided string"""
    return text.strip().removesuffix("\n")


def is_empty(line: str) -> bool:
    return not line or len(line.strip()) == 0


def is_directive(line: str) -> bool:
    return line.startswith("## ") and ":" in line


def is_comment(line: str) -> bool:
    return len(line) > 1 and line.startswith("#") and not is_directive(line)


def is_extended_directive(directive_name: str) -> bool:
    return directive_name.lower().startswith("x-")


def resolve_directive_name_and_locale(raw: str) -> tuple[str, str, Optional[TOCTextLocale]]:
    base = raw
    locale = None
    if "-" in raw:
        if raw.startswith("X-"):
            head, _, tail = raw.rpartition("-")
            if tail in TOCTextLocale.__members__:
                base = head
                locale = TOCTextLocale[tail]
        else:
            head, _, tail = raw.partition("-")
            if tail in TOCTextLocale.__members__:
                base = head
                locale = TOCTextLocale[tail]

    canonical = ALIAS_TO_CANONICAL.get(base.lower(), base)
    return canonical, base, locale


def parse_typed_value(raw_value: str, spec: TOCDirectiveSpec):
    _type = spec.ValueType

    if _type is TOCBoolType:
        val = StringToBoolean(raw_value)
        return TOCBoolType(raw_value, val)

    if _type is TOCIntValue:
        try:
            val = int(raw_value)
        except ValueError:
            raise ValueError(f"Expected integer for {spec.Name}, got: {raw_value}")
        return TOCIntValue(raw_value, val)

    if _type is TOCLocalizedDirectiveValue:
        val = str(raw_value)
        return TOCLocalizedDirectiveValue(val)

    if get_origin(_type) is TOCListValue:
        (list_type,) = get_args(_type)
        values = []

        if isinstance(raw_value, str):
            for v in raw_value.split(","):
                v = v.strip()
                if list_type is not str and not isinstance(v, list_type):
                    v = list_type(v)
                values.append(v)
        elif isinstance(raw_value, (list, tuple)):
            for v in raw_value:
                if not isinstance(v, list_type):
                    v = list_type(v)
                values.append(v)
        else:
            values.append(raw_value if isinstance(raw_value, list_type) else list_type(raw_value))

        return TOCListValue[list_type](raw_value if isinstance(raw_value, str) else ", ".join(str(v) for v in values), values)

    if get_origin(_type) is TOCEnumValue:
        (enum_type,) = get_args(_type)
        return TOCEnumValue[enum_type](raw_value, enum_type[raw_value.strip()])

    if _type in CONDITION_DIRECTIVES_TO_CLASS.values():
        if isinstance(raw_value, str):
            values = frozenset(v.strip() for v in raw_value.split(",") if v.strip())
        else:
            values = frozenset(raw_value)
        return _type(values)

    if not isinstance(raw_value, _type):
        return _type(raw_value)

    return raw_value


def extract_inline_conditions(text: str) -> tuple[str, list[TOCCondition], str]:
    """Pulls the recognized `[Condition args]` blocks out of `text`.

    Returns the remaining text, the parsed conditions, and the raw blocks joined in
    source order. Bracketed text that isn't a known condition is left in place.
    """
    conditions: list[TOCCondition] = []
    blocks: list[str] = []

    def replace(match: re.Match) -> str:
        parsed = parse_condition(match.group(0)[1:-1])
        if parsed is None:
            return match.group(0)
        conditions.append(parsed)
        blocks.append(match.group(0))
        return ""

    remaining = INLINE_CONDITION_PATTERN.sub(replace, text)
    return remaining, conditions, " ".join(blocks)


def parse_directive_line(line_no: int, line: str) -> Optional[TOCDirectiveLine]:
    name, value = line.split(": ", 1)
    name = name.split(" ", 1)[1]

    remaining, conditions, conditions_raw = extract_inline_conditions(value)
    if conditions:
        line_ending = value[len(value.rstrip("\r\n")) :]
        value = remaining.strip() + line_ending

    canonical, base, locale = resolve_directive_name_and_locale(name)
    is_extended = is_extended_directive(canonical)

    if is_extended:
        parsed_value = TOCLocalizedDirectiveValue(value)
        if locale is not None:
            parsed_value.set_translation(locale, cleanup_text(value))
    else:
        spec = TOC_DIRECTIVES.get(canonical)
        if spec is None:
            for spec_name, func in ALIAS_FUNCTIONS.items():
                if func(base):
                    matched = TOC_DIRECTIVES.get(spec_name)
                    if matched is not None:
                        spec = matched
                        canonical = spec.Name
                        break

        if spec is None:
            parsed_value = TOCUnkValue(value, cleanup_text(value))
        else:
            parsed_value = parse_typed_value(value, spec)

    return TOCDirectiveLine(
        RawText=line,
        CanonicalName=canonical,
        RawName=base,
        Locale=locale,
        Value=parsed_value,
        IsExtendedDirective=is_extended,
        LineNumber=line_no,
        Conditions=conditions or None,
        ConditionsRaw=conditions_raw,
    )


def split_file_path_and_conditions(line: str):
    line = line.strip()
    depth = 0

    for i, char in enumerate(line):
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
        elif char.isspace() and depth == 0:
            path = line[:i]
            rest = line[i:].strip()
            return path, FILE_CONDITION_VARIABLE_PATTERN.findall(rest)

    return line, []


def parse_condition(text: str) -> Optional[TOCCondition]:
    parts = text.split(None, 1)
    if not parts:
        return None
    name, *rest = parts
    args = []

    if rest:
        args = [a.strip() for a in rest[0].split(",") if a.strip()]

    condition_class = CONDITION_DIRECTIVES_LOWER.get(name.lower())

    if condition_class:
        return condition_class(frozenset(resolve_condition_value(condition_class, arg) for arg in args))

    return None


def parse_file_line(line_no: int, line: str):
    raw_path, condition_texts = split_file_path_and_conditions(line)
    conditions = [parsed for text in condition_texts if (parsed := parse_condition(text)) is not None]
    if not conditions:
        return TOCFileEntryLine(
            line_no,
            line,
            FileEntry=TOCFileEntry(raw_path),
        )

    return TOCFileEntryLine(
        line_no,
        line,
        FileEntry=TOCFileEntry(raw_path, conditions),
    )


def parse_comment(line_no: int, line: str) -> TOCCommentLine:
    value = cleanup_text(line.lstrip("#"))
    return TOCCommentLine(line_no, line, value)


@dataclass
class TOCAST:
    Lines: list[TOCLineNode]

    @classmethod
    def from_lines(cls, lines: list[str]):
        toc_lines = []
        for line_no, raw_line in enumerate(lines):
            stripped = raw_line.rstrip("\n")
            if len(stripped) > PYTOC_CLIENT_MAX_LINE_LENGTH:
                warnings.warn(
                    f"Line {line_no + 1} exceeds {PYTOC_CLIENT_MAX_LINE_LENGTH} characters ({len(stripped)} chars). The WoW client will not read more than {PYTOC_CLIENT_MAX_LINE_LENGTH} characters per line.",
                    UserWarning,
                    stacklevel=3,
                )
            if is_empty(raw_line):
                toc_lines.append(TOCEmptyLine(line_no, raw_line))
            elif is_directive(raw_line):
                node = parse_directive_line(line_no, raw_line)
                if node:
                    toc_lines.append(node)
            elif is_comment(raw_line):
                node = parse_comment(line_no, raw_line)
                toc_lines.append(node)
            else:
                node = parse_file_line(line_no, raw_line)
                toc_lines.append(node)

        return cls(toc_lines)

    @classmethod
    def empty(cls):
        lines = []
        return cls(lines)
