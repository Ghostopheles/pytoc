![Tests](https://github.com/Ghostopheles/pytoc/actions/workflows/tests.yml/badge.svg)

# pytoc

A Python package for reading and writing World of Warcraft addon [TOC](https://warcraft.wiki.gg/wiki/TOC_format) files.

## Installation

```
pip install wow-pytoc 
```

## Usage

### Reading a TOC file

```py
from pytoc import TOCFile, TOCTextLocale

toc = TOCFile("path/to/MyAddon.toc")

print(toc.Interface)          # TOCListValue[int] of all interface versions
print(toc.Title)              # base (enUS) value
print(toc.Title.get_translation(TOCTextLocale.frFR))
print(toc.ExtendedDirectives.get("X-Website"))
print(toc.UnknownDirectives.get("SomeUnknownField"))

for dep in toc.Dependencies:
    print(f"Required: {dep}")
for dep in toc.OptionalDeps:
    print(f"Optional: {dep}")

for file_line in toc.Files:
    entry = file_line.FileEntry
    print(entry.export())
```

### Writing a TOC file

Assign directives directly. Every form below is type-checked - the setter accepts
the natural Python value for each directive, and the getter returns the parsed wrapper.

```py
from pytoc import TOCFile, TOCGameType, TOCTextLocale

toc = TOCFile()
toc.Interface = 110000                    # or [110000, 110105], or "110000, 110105"
toc.Author = "Ghost"
toc.Title = "MyAddon"
toc.SavedVariables = ["MyAddonConfig", "MyAddonData"]
toc.LoadOnDemand = True
toc.AllowLoadGameType = TOCGameType.Classic

toc.set_translation("Title", TOCTextLocale.frFR, "MonAddon")
toc.set_translation("Title", TOCTextLocale.deDE, "MeinAddon")

toc.add_file("MyAddon.lua")
toc.add_file("MyAddon.xml")
toc.add_dependency("totalRP3", required=False)

toc.export("path/to/MyAddon.toc", overwrite=True)
```

Passing `None` (or `del`) removes a directive:

```py
toc.LoadOnDemand = None
del toc.SavedVariables
```

The wrapper types still work if you want to build a value explicitly:

```py
from pytoc import TOCListValue, TOCLocalizedDirectiveValue

toc.Interface = TOCListValue[int]("110000", [110000])
toc.Title = TOCLocalizedDirectiveValue("MyAddon", {TOCTextLocale.frFR: "MonAddon"})
```

### Custom and unknown directives

The game tolerates directives pytoc doesn't know about, and some external tooling
requires them. Assigning an unrecognised attribute writes a real directive line:

```py
toc.MyCustomThing = "value"        # -> '## MyCustomThing: value'
print(toc.MyCustomThing)
```

For names that aren't valid Python identifiers, use the explicit API:

```py
toc.set_directive("X-Website", "https://ghst.tools")
toc.set_directive("Title-deDE", "MeinAddon")

toc.get_directive("X-Website")
toc.remove_directive("X-Website")
```

Misspelling a *known* directive is rejected rather than silently written out:

```py
toc.interface = 110000   # AttributeError: 'interface' is not a directive; did you mean 'Interface'?
```

### Localization

`set_translation` edits one locale and leaves the rest alone. Values read back from
a localizable directive write through, so `set_translation` on them also persists.

```py
toc.Title = "MyAddon"
toc.set_translation("Title", TOCTextLocale.deDE, "MeinAddon")
toc.Title.set_translation(TOCTextLocale.frFR, "MonAddon")   # also persists

toc.get_translation("Title", TOCTextLocale.deDE)   # 'MeinAddon'
toc.set_translation("Title", TOCTextLocale.deDE, None)   # removes just '## Title-deDE'
```

### Round-trip

Reading and exporting an existing file produces byte-identical output.

```py
toc = TOCFile("MyAddon.toc")
toc.Author = "NewAuthor"
toc.export("MyAddon.toc", overwrite=True)
# Every line unchanged except ## Author:
```

### Load condition simulation

`TOCEvaluationContext` lets you simulate whether an addon (or a specific file entry) would load under given game conditions.

```py
from pytoc import (
    TOCFile, TOCEvaluationContext, TOCAllowLoadGameType,
    TOCGameType, TOCEnvironment, TOCTextLocale,
)

ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, TOCTextLocale.enUS)

toc = TOCFile("MyAddon.toc")
can_load, err = toc.can_load_addon(ctx)

# Per-file entry
for file_line in toc.Files:
    if file_line.FileEntry.should_load(ctx):
        print(file_line.FileEntry.resolve_path(ctx))
```

`resolve_path` expands the file path variables `[Family]`, `[Game]`, `[TextLocale]` and `[RegionalTextLocale]`. `[RegionalTextLocale]` needs a `Region` on the context; resolving it without one raises `ValueError`. Only the wiki-confirmed pairs are mapped so far (EU: enUS → enGB, ptBR → ptPT; NA: enGB → enUS, ptPT → ptBR); every other locale passes through unchanged.

```py
ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, TOCTextLocale.enUS, Region=TOCRegion.EU)
TOCFileEntry("Locales/[RegionalTextLocale].lua").resolve_path(ctx)  # "Locales/enGB.lua"
```

Variables are only expanded in file entries. In directive lines they are not expanded and stay in the value as literal text (`## Title: [Family] Addon` reads as `[Family] Addon`).

`[Bootstrap]` is accepted on file entries and directive lines. It takes no arguments and always passes, so it never changes whether something loads.

`[LoadIntoEnvironment global|secure]` (`TOCLoadIntoEnvironment`, values from `TOCAddonEnvironment`) names the addon environment a file is loaded into. Like `[Bootstrap]` it always passes evaluation; read its `Values` from the entry's `Conditions` to see where the file goes.

Condition values are case-insensitive and may be separated by commas, whitespace or both (`[AllowLoadGameType wrath cata mists]` and `[AllowLoadGameType wrath, cata, mists]` are the same). The same applies to the `AllowLoad*` directives. `AllowLoad`/`ExcludeLoad` take a `TOCEnvironment` (`Game`, `Glue`, `Both`), checked against the context's `Environment`. `AllowLoadEnvironment`/`ExcludeLoadEnvironment` take a `TOCAddonEnvironment` (`Global`, `Secure`), checked against the context's `AddonEnvironment`, which defaults to `Global`:

```py
ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, TOCTextLocale.enUS, AddonEnvironment=TOCAddonEnvironment.Secure)
```

### Conditional directives

Directive lines take the same inline load conditions as file entries, so one directive can have several variants:

```
## Title: My Addon
## Title: My Addon Forever [AllowLoadGameType forever]
```

Plain reads (`toc.Title`, `get_directive("Title")`) only see the lines **without** conditions. Pass a context to resolve the directive the way the client would: lines whose conditions fail are skipped, list directives accumulate, and otherwise the last line wins.

```py
forever = TOCEvaluationContext(TOCGameType.Forever, TOCEnvironment.Game, TOCTextLocale.enUS)

toc.Title  # "My Addon"
toc.get_directive("Title", forever)  # "My Addon Forever"
toc.get_directive_variants("Title")  # every Title line; check each line's .Conditions
```

Writes target one variant, picked by its conditions (order doesn't matter). Other variants are left alone.

```py
toc.Title = "Renamed"  # only the unconditional line
toc.set_directive("Title", "Forever Edition", conditions=[TOCAllowLoadGameType(frozenset({TOCGameType.Forever}))])
toc.remove_directive("Title", conditions=[...])  # one variant
toc.remove_directive("Title", all_variants=True)  # every Title line
```

## Notes/Quirks

> [!NOTE]
> - `Dependencies` and `OptionalDeps` are `TOCListValue[str]`; use `add_dependency(name, required=True/False)` to append safely. `Dependencies` is also read from `RequiredDeps`, `RequiredDep` and any directive starting with `Dep` or `RequiredDep`; `OptionalDeps` from any directive starting with `OptionalDep`.
> - `X-` prefixed fields are readable via `toc.ExtendedDirectives`, and unrecognised ones (non-`X-`, not in the known list) via `toc.UnknownDirectives`. Both are read-only snapshots - write with `set_directive`.
> - Unrecognised directives **are** preserved and exported; they round-trip like any other line.
> - Multiple occurrences of the same directive are merged - last value wins for scalars, values are combined for list fields.
> - Comments and blank lines are preserved on round-trip.
> - Directive attributes are descriptors, so a type checker won't narrow them across a `is not None` check (each access re-reads the file). Bind to a local first:
>   ```py
>   title = toc.Title
>   if title is not None:
>       print(title.get_translation(TOCTextLocale.deDE))
>   ```
> - Because arbitrary directives are assignable, a type checker cannot flag a typo'd attribute name. Typos that resemble a known directive are caught at runtime instead.
