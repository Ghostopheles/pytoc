# Unreleased

- New directives: `PrivateSavedVariables` (boolean) and `BindingsFile` (path to a bindings XML file).

# 0.9.0

## Writing directives

- Directives can now be set with plain values, and type checkers accept it: `toc.Interface = 120100`, `toc.Title = "MyAddon"`. Before, you had to build a wrapper object by hand.
- Setting an attribute that isn't a known directive (`toc.MyCustomThing = "value"`) now adds that directive to the file.
- New `set_directive`, `get_directive` and `remove_directive` methods, for names that can't be Python attributes, like `X-Website`.
- `del toc.Interface` removes a directive.
- New `set_translation` / `get_translation` methods. `toc.Title.set_translation(...)` now actually saves the change to the file.
- A typo in a known directive name (`toc.interface = ...`) raises an `AttributeError` that suggests the right name, instead of quietly writing a bad line.
- `ExtendedDirectives` and `UnknownDirectives` are now read-only. Writing to them raises an error instead of doing nothing.
- Load conditions can be set to a single value: `toc.AllowLoadGameType = TOCGameType.Classic`.

## Inline conditions

- Directive lines can now end with load conditions, like the game supports: `## Title: X [AllowLoadGameType forever]`. The condition is kept exactly as written when the file is saved.
  - A plain read (`toc.Title`, `get_directive`) only sees lines without conditions.
  - Pass a `TOCEvaluationContext` to `get_directive(name, ctx)` or `get_translation(..., ctx)` to get the value the game would use. `can_load_addon` now works this way too.
  - `set_directive`, `set_translation` and `remove_directive` accept `conditions=` to target one specific line. `remove_directive(..., all_variants=True)` removes all of them. Setting an attribute only changes the line without conditions.
  - New `get_directive_variants(name)` lists every line for a directive along with its conditions.
- Condition names and values are case-insensitive.
- Condition values can be separated by spaces as well as commas.

## Conditions and game types

- New game types: `forever`, `camelot` and `cata`.
- New `[Bootstrap]` condition (`TOCBootstrap`). It is read and saved, but never blocks loading.
- New `[LoadIntoEnvironment global|secure]` file condition (`TOCLoadIntoEnvironment`). It never blocks loading.
- New `TOCAddonEnvironment` enum (`Global`, `Secure`) and `TOCEvaluationContext.AddonEnvironment` setting (defaults to `Global`). `AllowLoadEnvironment` and `ExcludeLoadEnvironment` now use these values.

## Fixes

- When a directive that takes one value appears more than once, the **last** line now wins (it used to be the first), like in the game.
- `## AllowLoadGameType: a, b` and the other condition directives were read as one value that included the comma and newline. They are now split correctly.
- `AllowLoad*` values are now converted to their enums instead of left as raw text.
- `RequiredDep*` directives are now read as `Dependencies`, and `OptionalDep*` as `OptionalDeps`.
- `TOCCondition.export` sorts its values, so saved condition text is always in the same order.

## Other

- `pytoc` now defines `__all__` and is type-checked with `pyright` in CI.

## Breaking changes

- `TOCFile` no longer uses a metaclass. `_DirectiveDescriptor` and `_TOCFileMeta` are removed.
- Setting an unknown attribute on a `TOCFile` now changes the file, not just the Python object.
- `TOCEnvironment.Global` is renamed to `TOCEnvironment.Game`, to match the game's `AllowLoad` values (`Game`, `Glue`, `Both`).
