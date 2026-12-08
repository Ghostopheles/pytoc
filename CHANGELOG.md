# Unreleased

- Directive attributes are now fully typed for **writing**, not just reading. `toc.Interface = 120100` and `toc.Title = "MyAddon"` type-check; previously the declared type only described the getter, so every assignment needed a hand-built wrapper object.
- Added a write path for arbitrary directives. Assigning an unrecognised attribute (`toc.MyCustomThing = "value"`) now writes a real directive line instead of creating a dead instance attribute. `set_directive` / `get_directive` / `remove_directive` handle names that aren't valid Python identifiers, e.g. `X-Website`.
- Added `set_translation` / `get_translation` on `TOCFile`, and `toc.Title.set_translation(...)` now writes back to the file instead of mutating a throwaway object.
- `del toc.Interface` removes a directive.
- Misspelling a known directive (`toc.interface = ...`) raises `AttributeError` naming the correct spelling, instead of silently writing a junk line.
- `ExtendedDirectives` and `UnknownDirectives` return read-only mappings, so writes to them raise instead of being silently lost.
- Load conditions accept a bare value: `toc.AllowLoadGameType = TOCGameType.Classic`.
- `pytoc` now ships an explicit `__all__` and is checked by `pyright` in CI.

**Breaking:** `TOCFile` no longer uses a metaclass, and `_DirectiveDescriptor` / `_TOCFileMeta` are gone. Assigning an unknown attribute now mutates the file rather than the instance.

# 0.8.0

- Rewrote most of the backend data to finally actually (for real) support reading in a file, and exporting out an identical file.
- No new features, but infrastructure. Too bad!
- It's entirely possible there are breaking changes in here. Beware.
