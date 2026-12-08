![Tests](https://github.com/Ghostopheles/pytoc/actions/workflows/tests.yml/badge.svg)
![GitHub Tag](https://img.shields.io/github/v/tag/Ghostopheles/pytoc) ![PyPI Downloads](https://img.shields.io/pypi/dm/wow-pytoc)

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

Set directives with plain Python values. Type checkers understand all of these. Reading a directive back gives you pytoc's wrapper object for it.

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

To remove a directive, set it to `None` or use `del`:

```py
toc.LoadOnDemand = None
del toc.SavedVariables
```

You can still build the wrapper objects yourself if you want:

```py
from pytoc import TOCListValue, TOCLocalizedDirectiveValue

toc.Interface = TOCListValue[int]("110000", [110000])
toc.Title = TOCLocalizedDirectiveValue("MyAddon", {TOCTextLocale.frFR: "MonAddon"})
```

### Custom and unknown directives

The game ignores directives it doesn't recognise, and some tools rely on custom ones. Setting an attribute pytoc doesn't know about adds that directive to the file:

```py
toc.MyCustomThing = "value"        # -> '## MyCustomThing: value'
print(toc.MyCustomThing)
```

For names that can't be Python attributes, use these methods:

```py
toc.set_directive("X-Website", "https://ghst.tools")
toc.set_directive("Title-deDE", "MeinAddon")

toc.get_directive("X-Website")
toc.remove_directive("X-Website")
```

A typo in a known directive name raises an error instead of writing a bad line:

```py
toc.interface = 110000   # AttributeError: 'interface' is not a directive; did you mean 'Interface'?
```

### Localization

`set_translation` changes one language and leaves the others alone. Calling `set_translation` on a value you read from the file (like `toc.Title`) also saves the change to the file.

```py
toc.Title = "MyAddon"
toc.set_translation("Title", TOCTextLocale.deDE, "MeinAddon")
toc.Title.set_translation(TOCTextLocale.frFR, "MonAddon")   # also saved

toc.get_translation("Title", TOCTextLocale.deDE)   # 'MeinAddon'
toc.set_translation("Title", TOCTextLocale.deDE, None)   # removes just '## Title-deDE'
```

### Editing an existing file

Loading a file and saving it again gives the exact same bytes. Only the lines you change are different.

```py
toc = TOCFile("MyAddon.toc")
toc.Author = "NewAuthor"
toc.export("MyAddon.toc", overwrite=True)
# Every line unchanged except ## Author:
```

### Checking whether an addon would load

A `TOCEvaluationContext` describes a game setup: game type, environment, language and so on. Use it to check whether an addon, or a single file in it, would load in that setup.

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

#### Path variables

`resolve_path` fills in the variables `[Family]`, `[Game]`, `[TextLocale]` and `[RegionalTextLocale]` in a file path.

`[RegionalTextLocale]` needs a `Region` on the context, or it raises `ValueError`. Only these swaps are mapped so far (confirmed on the wiki); every other locale stays the same:

- EU: enUS → enGB, ptBR → ptPT
- NA: enGB → enUS, ptPT → ptBR

```py
from pytoc import TOCFileEntry, TOCRegion

ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, TOCTextLocale.enUS, Region=TOCRegion.EU)
TOCFileEntry("Locales/[RegionalTextLocale].lua").resolve_path(ctx)  # "Locales/enGB.lua"
```

Variables are only filled in for file paths. In directive lines they stay as plain text (`## Title: [Family] Addon` reads as `[Family] Addon`).

#### Conditions

- `[Bootstrap]` can go on file entries and directive lines. It takes no values and never stops anything from loading.
- `[LoadIntoEnvironment global|secure]` (`TOCLoadIntoEnvironment`) says which addon environment a file loads into. It also never stops anything from loading. To see the environment, read its `Values` from the entry's `Conditions`.
- Condition values are case-insensitive and can be separated by commas, spaces or both. `[AllowLoadGameType wrath cata mists]` and `[AllowLoadGameType wrath, cata, mists]` mean the same thing. The same goes for the `AllowLoad*` directives.

There are two different environment settings, so don't mix them up:

- `AllowLoad` / `ExcludeLoad` take a `TOCEnvironment` (`Game`, `Glue`, `Both`) and are checked against the context's `Environment`.
- `AllowLoadEnvironment` / `ExcludeLoadEnvironment` take a `TOCAddonEnvironment` (`Global`, `Secure`) and are checked against the context's `AddonEnvironment`, which defaults to `Global`:

```py
ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, TOCTextLocale.enUS, AddonEnvironment=TOCAddonEnvironment.Secure)
```

### Directives with conditions

Directive lines can have load conditions too, so one directive can appear on several lines with different conditions:

```
## Title: My Addon
## Title: My Addon Forever [AllowLoadGameType forever]
```

A plain read (`toc.Title`, `get_directive("Title")`) only sees lines **without** conditions. To get the value the game would use, pass a context. Lines whose conditions don't match are skipped. For list directives, the remaining values are combined. For everything else, the last matching line wins.

```py
forever = TOCEvaluationContext(TOCGameType.Forever, TOCEnvironment.Game, TOCTextLocale.enUS)

toc.Title  # "My Addon"
toc.get_directive("Title", forever)  # "My Addon Forever"
toc.get_directive_variants("Title")  # every Title line; check each line's .Conditions
```

A write changes one line, picked by its conditions (their order doesn't matter). Other lines for the same directive are left alone.

```py
toc.Title = "Renamed"  # only the unconditional line
toc.set_directive("Title", "Forever Edition", conditions=[TOCAllowLoadGameType(frozenset({TOCGameType.Forever}))])
toc.remove_directive("Title", conditions=[...])  # one variant
toc.remove_directive("Title", all_variants=True)  # every Title line
```

## Notes

> [!NOTE]
> - `Dependencies` and `OptionalDeps` are lists. Use `add_dependency(name, required=True/False)` to add to them.
> - `Dependencies` also picks up `RequiredDeps`, `RequiredDep` and any directive starting with `Dep` or `RequiredDep`. `OptionalDeps` picks up any directive starting with `OptionalDep`.
> - `X-` directives are in `toc.ExtendedDirectives`. Other directives pytoc doesn't know are in `toc.UnknownDirectives`. Both are read-only; use `set_directive` to change them.
> - Unknown directives are kept and saved like any other line.
> - If a directive appears more than once, list directives combine all values and other directives use the last one.
> - Comments and blank lines are kept when saving.
> - Each time you access a directive attribute, it is read from the file again. Because of that, a type checker won't remember an `is not None` check. Save it to a variable first:
>   ```py
>   title = toc.Title
>   if title is not None:
>       print(title.get_translation(TOCTextLocale.deDE))
>   ```
> - Since any attribute name can be set, a type checker can't catch typos in directive names. pytoc catches typos that look like a known directive name when the code runs.
