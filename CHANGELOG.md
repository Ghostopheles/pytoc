# Unreleased

- Directive attributes are now fully typed for **writing**, not just reading. `toc.Interface = 120100` and `toc.Title = "MyAddon"` type-check; previously the declared type only described the getter, so every assignment needed a hand-built wrapper object.
- Added a write path for arbitrary directives. Assigning an unrecognised attribute (`toc.MyCustomThing = "value"`) now writes a real directive line instead of creating a dead instance attribute. `set_directive` / `get_directive` / `remove_directive` handle names that aren't valid Python identifiers, e.g. `X-Website`.
- Added `set_translation` / `get_translation` on `TOCFile`, and `toc.Title.set_translation(...)` now writes back to the file instead of mutating a throwaway object.
- `del toc.Interface` removes a directive.
- Misspelling a known directive (`toc.interface = ...`) raises `AttributeError` naming the correct spelling, instead of silently writing a junk line.
- `ExtendedDirectives` and `UnknownDirectives` return read-only mappings, so writes to them raise instead of being silently lost.
- Load conditions accept a bare value: `toc.AllowLoadGameType = TOCGameType.Classic`.
- `pytoc` now ships an explicit `__all__` and is checked by `pyright` in CI.
- Directive lines now support inline load conditions (`## Title: X [AllowLoadGameType forever]`), matching the client. Conditions are parsed off the value and kept verbatim on export.
  - Plain reads (`toc.Title`, `get_directive`) only see unconditional lines. `get_directive(name, ctx)` / `get_translation(..., ctx)` resolve a directive for a given `TOCEvaluationContext`, and `can_load_addon` now uses that resolution.
  - `set_directive`, `set_translation` and `remove_directive` take `conditions=` to target one variant; `remove_directive(..., all_variants=True)` removes every line. Assigning an attribute only touches the unconditional line.
  - Added `get_directive_variants(name)` to list every line for a directive with its conditions.
- When a scalar directive appears more than once, the **last** line now wins (previously the first), matching the client.
- Inline condition names are matched case-insensitively.
- Fixed `## AllowLoadGameType: a, b` (and the other condition directives) being parsed as a single value containing the comma and trailing newline.
- `TOCCondition.export` sorts its values, so exported condition text is deterministic.
- Added the `forever`, `camelot` and `cata` game types.
- Added the argumentless `[Bootstrap]` condition (`TOCBootstrap`). It is parsed and round-tripped, and always passes evaluation.
- Added the `[LoadIntoEnvironment global|secure]` file condition (`TOCLoadIntoEnvironment`). It always passes evaluation.
- Added `TOCAddonEnvironment` (`Global`, `Secure`) and `TOCEvaluationContext.AddonEnvironment` (default `Global`). `AllowLoadEnvironment` / `ExcludeLoadEnvironment` now take `TOCAddonEnvironment` values and evaluate against it.
- `RequiredDep*` directives are read as `Dependencies`, and `OptionalDep*` as `OptionalDeps`.
- Condition values may be separated by whitespace as well as commas, and `AllowLoad*` directive values now resolve to their enums (previously kept as raw strings).

**Breaking:** `TOCFile` no longer uses a metaclass, and `_DirectiveDescriptor` / `_TOCFileMeta` are gone. Assigning an unknown attribute now mutates the file rather than the instance.

**Breaking:** `TOCEnvironment.Global` is renamed to `TOCEnvironment.Game`, matching the client's `AllowLoad` values (`Game`, `Glue`, `Both`).

# 0.8.0

- Rewrote most of the backend data to finally actually (for real) support reading in a file, and exporting out an identical file.
- No new features, but infrastructure. Too bad!
- It's entirely possible there are breaking changes in here. Beware.
