"""Assignments that must NOT type-check.

Not collected by pytest (no `test_` prefix) — this file exists for pyright only.
Every `# type: ignore` below marks a line that is *required* to produce an error.
`reportUnnecessaryTypeIgnoreComment = "error"` in pyproject.toml means the build
breaks if any of these ever start type-checking, which would mean the descriptor
contract silently loosened.

All of these still work at runtime; the point is that the checker flags them.
"""

from pytoc import TOCFile, TOCListValue, TOCLocalizedDirectiveValue

toc = TOCFile()

# localized directives take text, not arbitrary objects
toc.Title = 12345  # type: ignore
toc.Notes = ["a", "b"]  # type: ignore

# a str list is not an int list, and vice versa
toc.SavedVariables = [42, 99]  # type: ignore
toc.Interface = 1.5  # type: ignore
toc.Interface = TOCListValue[str]("Foo", ["Foo"])  # type: ignore

# booleans are not lists
toc.LoadOnDemand = ["1"]  # type: ignore

# load conditions take environments/game types/locales, not numbers
toc.AllowLoadGameType = 5  # type: ignore

# reads are the wrapper type, never the bare primitive
title: str = toc.Title  # type: ignore
interface: list[int] = toc.Interface  # type: ignore

# the wrapper types are not interchangeable
localized: TOCLocalizedDirectiveValue | None = toc.SavedVariables  # type: ignore
