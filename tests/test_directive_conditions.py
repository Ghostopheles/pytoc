import pytest

from pathlib import Path

from pytoc import *
from pytoc.parser import parse_file_line

SOURCE = """## Interface: 120000
## Title: My Addon
## Title: My Addon Forever [AllowLoadGameType forever]
## Title-deDE: Mein Addon
## Title-deDE: Mein Addon Klassisch [AllowLoadGameType vanilla, mists]
## Version: 1.0 [ExcludeLoadGameType standard]
## Notes: Has [brackets] that are not conditions
## Dependencies: Base
## Dependencies: ClassicLib [allowloadgametype vanilla]
## SavedVariables: MyDB
## AllowLoadGameType: standard, forever
## X-Website: https://example.com
## X-Website: https://forever.example.com [AllowLoadGameType forever]

Main.lua
"""

FOREVER = TOCEvaluationContext(TOCGameType.Forever, TOCEnvironment.Game, TOCTextLocale.enUS)
STANDARD = TOCEvaluationContext(TOCGameType.Standard, TOCEnvironment.Game, TOCTextLocale.enUS)
VANILLA = TOCEvaluationContext(TOCGameType.Vanilla, TOCEnvironment.Game, TOCTextLocale.deDE)


def forever_only() -> list[TOCCondition]:
    return [TOCAllowLoadGameType(frozenset({TOCGameType.Forever}))]


@pytest.fixture
def toc_path(tmp_path: Path) -> Path:
    path = tmp_path / "Addon.toc"
    path.write_bytes(SOURCE.encode("utf-8"))
    return path


@pytest.fixture
def toc(toc_path: Path) -> TOCFile:
    return TOCFile(toc_path)


def exported(toc: TOCFile, tmp_path: Path) -> list[str]:
    out = tmp_path / "Out.toc"
    toc.export(out, overwrite=True)
    return out.read_text(encoding="utf-8").splitlines()


def test_round_trip_is_byte_exact(toc: TOCFile, toc_path: Path, tmp_path: Path):
    out = tmp_path / "RoundTrip.toc"
    toc.export(out)
    assert out.read_bytes() == toc_path.read_bytes()


def test_conditions_are_parsed_off_the_value(toc: TOCFile):
    variants = toc.get_directive_variants("Title")
    assert [str(n.Value) for n in variants] == ["My Addon", "My Addon Forever", "Mein Addon", "Mein Addon Klassisch"]
    assert variants[0].Conditions is None
    assert variants[1].Conditions == [TOCAllowLoadGameType(frozenset({"forever"}))]
    assert variants[3].Conditions == [TOCAllowLoadGameType(frozenset({"vanilla", "mists"}))]


def test_unknown_brackets_stay_in_the_value(toc: TOCFile):
    assert toc.Notes == "Has [brackets] that are not conditions"
    assert toc.get_directive_variants("Notes")[0].Conditions is None


def test_condition_names_are_case_insensitive(toc: TOCFile):
    (_, classic_dep) = toc.get_directive_variants("Dependencies")
    assert classic_dep.Conditions == [TOCAllowLoadGameType(frozenset({"vanilla"}))]


def test_context_free_reads_only_see_unconditional_lines(toc: TOCFile):
    assert toc.Title == "My Addon"
    assert toc.Title.get_translation(TOCTextLocale.deDE) == "Mein Addon"
    assert toc.Version is None
    assert toc.Dependencies == ["Base"]
    assert toc.ExtendedDirectives["X-Website"] == "https://example.com"


def test_context_resolution_last_matching_line_wins(toc: TOCFile):
    assert toc.get_directive("Title", FOREVER) == "My Addon Forever"
    assert toc.get_directive("Title", STANDARD) == "My Addon"
    assert toc.get_directive("Title-deDE", VANILLA) == "Mein Addon Klassisch"
    assert toc.get_translation("Title", TOCTextLocale.deDE, FOREVER) == "Mein Addon"
    assert toc.get_directive("X-Website", FOREVER) == "https://forever.example.com"


def test_context_resolution_exclude_conditions(toc: TOCFile):
    assert toc.get_directive("Version", STANDARD) is None
    assert toc.get_directive("Version", FOREVER) == "1.0"


def test_context_resolution_accumulates_list_directives(toc: TOCFile):
    assert toc.get_directive("Dependencies", STANDARD) == ["Base"]
    assert toc.get_directive("Dependencies", VANILLA) == ["Base", "ClassicLib"]


def test_directive_condition_values_are_split(toc: TOCFile):
    assert toc.AllowLoadGameType == TOCAllowLoadGameType(frozenset({"standard", "forever"}))
    assert toc.AllowLoadGameType.evaluate(FOREVER)


def test_can_load_addon_uses_conditional_dependencies(toc: TOCFile):
    ctx = TOCEvaluationContext(TOCGameType.Forever, TOCEnvironment.Game, TOCTextLocale.enUS)
    ctx.load_addon("Base")
    assert toc.can_load_addon(ctx) == (True, TOCAddonLoadError.Success)

    toc.AllowLoadGameType = [TOCGameType.Forever, TOCGameType.Vanilla]
    vanilla = TOCEvaluationContext(TOCGameType.Vanilla, TOCEnvironment.Game, TOCTextLocale.enUS)
    vanilla.load_addon("Base")
    assert toc.can_load_addon(vanilla) == (False, TOCAddonLoadError.MissingDependency)
    vanilla.load_addon("ClassicLib")
    assert toc.can_load_addon(vanilla) == (True, TOCAddonLoadError.Success)


def test_attribute_write_only_touches_unconditional_line(toc: TOCFile, tmp_path: Path):
    toc.Title = "Renamed"
    lines = exported(toc, tmp_path)
    assert "## Title: Renamed" in lines
    assert "## Title: My Addon Forever [AllowLoadGameType forever]" in lines
    assert "## Title-deDE: Mein Addon Klassisch [AllowLoadGameType vanilla, mists]" in lines


def test_rewriting_a_variant_keeps_its_condition_text(toc: TOCFile, tmp_path: Path):
    toc.set_directive("Title", "Forever Edition", conditions=forever_only())
    toc.set_directive("Title-deDE", "Klassik", conditions=[TOCAllowLoadGameType(frozenset({"mists", "vanilla"}))])
    lines = exported(toc, tmp_path)
    assert lines[2] == "## Title: Forever Edition [AllowLoadGameType forever]"
    assert lines[4] == "## Title-deDE: Klassik [AllowLoadGameType vanilla, mists]"
    assert toc.get_directive("Title") == "My Addon"


def test_new_variant_is_inserted_after_existing_lines(toc: TOCFile, tmp_path: Path):
    toc.set_directive("Version", "2.0")
    toc.set_directive("Title", "My Addon Classic", conditions=[TOCAllowLoadGameType(frozenset({TOCGameType.Classic}))])
    lines = exported(toc, tmp_path)
    assert lines[5] == "## Title: My Addon Classic [AllowLoadGameType classic]"
    assert lines[7] == "## Version: 2.0"
    assert toc.get_directive("Version", STANDARD) == "2.0"


def test_new_variant_for_unknown_directive(toc: TOCFile, tmp_path: Path):
    toc.set_directive("X-Website", "https://changed.example.com", conditions=forever_only())
    toc.set_directive("X-Custom", "yes", conditions=forever_only())
    lines = exported(toc, tmp_path)
    assert "## X-Website: https://changed.example.com [AllowLoadGameType forever]" in lines
    assert "## X-Custom: yes [AllowLoadGameType forever]" in lines
    assert toc.get_directive("X-Custom") is None
    assert toc.get_directive("X-Custom", FOREVER) == "yes"


def test_removing_a_variant(toc: TOCFile):
    toc.remove_directive("Title", conditions=forever_only())
    assert [str(n.Value) for n in toc.get_directive_variants("Title")] == ["My Addon", "Mein Addon", "Mein Addon Klassisch"]

    del toc.Dependencies
    assert [n.Conditions is not None for n in toc.get_directive_variants("Dependencies")] == [True]


def test_removing_all_variants(toc: TOCFile):
    toc.remove_directive("Title-deDE", all_variants=True)
    assert [str(n.Value) for n in toc.get_directive_variants("Title")] == ["My Addon", "My Addon Forever"]

    toc.remove_directive("Title", all_variants=True)
    toc.remove_directive("X-Website", all_variants=True)
    assert toc.get_directive_variants("Title") == []
    assert toc.get_directive_variants("X-Website") == []


def test_new_game_types_have_families():
    assert TOC_GAME_TYPE_TO_FAMILY[TOCGameType.Forever] == TOCFamily.Mainline
    assert TOC_GAME_TYPE_TO_FAMILY[TOCGameType.Camelot] == TOCFamily.Mainline
    assert TOC_GAME_TYPE_TO_FAMILY[TOCGameType.Cata] == TOCFamily.Classic


@pytest.mark.parametrize(
    "line, ctx",
    [
        ("A.lua [AllowLoadGameType Camelot]", TOCEvaluationContext(TOCGameType.Camelot, TOCEnvironment.Game, TOCTextLocale.enUS)),
        (
            "A.lua [AllowLoadEnvironment secure]",
            TOCEvaluationContext(TOCGameType.Standard, TOCEnvironment.Game, TOCTextLocale.enUS, AddonEnvironment=TOCAddonEnvironment.Secure),
        ),
        ("A.lua [AllowLoadTextLocale ENUS]", TOCEvaluationContext(TOCGameType.Standard, TOCEnvironment.Game, TOCTextLocale.enUS)),
    ],
)
def test_condition_values_are_case_insensitive(line: str, ctx: TOCEvaluationContext):
    entry = parse_file_line(1, line).FileEntry
    assert entry.should_load(ctx)
    assert entry.export() == line.replace("Camelot", "camelot").replace("secure", "Secure").replace("ENUS", "enUS")


def test_multiple_condition_blocks_on_one_line():
    entry = parse_file_line(1, "ForeverOnly.lua [AllowLoadGameType CAMELOT][ExcludeLoadGameType Standard, classic]").FileEntry
    assert entry.should_load(TOCEvaluationContext(TOCGameType.Camelot, TOCEnvironment.Game, TOCTextLocale.enUS))
    assert not entry.should_load(STANDARD)


@pytest.mark.parametrize(
    "line",
    [
        "A.lua [AllowLoadGameType wrath cata mists]",
        "A.lua [AllowLoadGameType wrath, cata mists]",
        "A.lua [AllowLoadGameType wrath,cata,  mists]",
    ],
)
def test_condition_values_split_on_commas_and_whitespace(line: str):
    entry = parse_file_line(1, line).FileEntry
    assert entry.Conditions == [TOCAllowLoadGameType(frozenset({TOCGameType.Wrath, TOCGameType.Cata, TOCGameType.Mists}))]


def test_directive_condition_values_split_and_resolve(tmp_path: Path):
    path = tmp_path / "Split.toc"
    path.write_bytes(b"## AllowLoadGameType: Vanilla tbc, MAINLINE\n")
    toc = TOCFile(path)
    assert toc.AllowLoadGameType is not None
    assert toc.AllowLoadGameType.Values == frozenset({TOCGameType.Vanilla, TOCGameType.TBC, TOCGameType.Mainline})
    assert all(isinstance(v, TOCGameType) for v in toc.AllowLoadGameType.Values)


@pytest.mark.parametrize("source", [b"## AllowLoad: Game\n", b"## AllowLoad: game\n", b"## Title: A [AllowLoad game]\n"])
def test_game_environment_values(source: bytes, tmp_path: Path):
    path = tmp_path / "Game.toc"
    path.write_bytes(source)
    toc = TOCFile(path)
    node = toc._AST.Lines[0]
    condition = node.Conditions[0] if node.Conditions else node.Value
    assert condition.Values == frozenset({TOCEnvironment.Game})
    assert condition.evaluate(STANDARD)
    assert not condition.evaluate(TOCEvaluationContext(TOCGameType.Standard, TOCEnvironment.Glue, TOCTextLocale.enUS))
    out = tmp_path / "Out.toc"
    toc.export(out)
    assert out.read_bytes() == source


def test_global_is_not_a_game_environment(tmp_path: Path):
    path = tmp_path / "Global.toc"
    path.write_bytes(b"## AllowLoad: Global\n")
    assert TOCFile(path).AllowLoad == TOCAllowLoad(frozenset({"Global"}))


@pytest.mark.parametrize(
    "line, values",
    [
        ("A.lua [AllowLoadEnvironment Global]", {TOCAddonEnvironment.Global}),
        ("A.lua [AllowLoadEnvironment global, SECURE]", {TOCAddonEnvironment.Global, TOCAddonEnvironment.Secure}),
    ],
)
def test_allow_load_environment_uses_addon_environment(line: str, values: set[TOCAddonEnvironment]):
    entry = parse_file_line(1, line).FileEntry
    assert entry.Conditions == [TOCAllowLoadEnvironment(frozenset(values))]
    for env in TOCAddonEnvironment:
        ctx = TOCEvaluationContext(TOCGameType.Standard, TOCEnvironment.Game, TOCTextLocale.enUS, AddonEnvironment=env)
        assert entry.should_load(ctx) == (env in values)


def test_exclude_load_environment_uses_addon_environment():
    entry = parse_file_line(1, "A.lua [ExcludeLoadEnvironment Secure]").FileEntry
    assert entry.should_load(STANDARD)
    assert not entry.should_load(
        TOCEvaluationContext(TOCGameType.Standard, TOCEnvironment.Game, TOCTextLocale.enUS, AddonEnvironment=TOCAddonEnvironment.Secure)
    )


def test_evaluation_context_defaults_to_global_addon_environment():
    assert STANDARD.AddonEnvironment is TOCAddonEnvironment.Global


def test_unknown_condition_values_are_kept_raw():
    entry = parse_file_line(1, "A.lua [AllowLoadGameType NotAGameType]").FileEntry
    assert entry.Conditions is not None
    assert entry.Conditions[0].Values == frozenset({"NotAGameType"})


def test_condition_value_case_does_not_split_variants(tmp_path: Path):
    path = tmp_path / "Case.toc"
    path.write_bytes(b"## Title: A [AllowLoadGameType FOREVER]\n")
    toc = TOCFile(path)
    toc.remove_directive("Title", conditions=forever_only())
    assert toc.get_directive_variants("Title") == []


BOOTSTRAP_SOURCE = """## Interface: 120000
## Title: My Addon
## Title: My Addon Boot [Bootstrap]

Core.lua [Bootstrap]
Main.lua [bootstrap] [AllowLoadGameType standard]
"""


@pytest.fixture
def bootstrap_path(tmp_path: Path) -> Path:
    path = tmp_path / "Bootstrap.toc"
    path.write_bytes(BOOTSTRAP_SOURCE.encode("utf-8"))
    return path


def test_bootstrap_round_trip_is_byte_exact(bootstrap_path: Path, tmp_path: Path):
    out = tmp_path / "RoundTrip.toc"
    TOCFile(bootstrap_path).export(out)
    assert out.read_bytes() == bootstrap_path.read_bytes()


def test_bootstrap_file_entries_parse_and_load(bootstrap_path: Path):
    toc = TOCFile(bootstrap_path)
    core, main = (line.FileEntry for line in toc.Files)
    assert core.RawFilePath == "Core.lua"
    assert core.Conditions == [TOCBootstrap()]
    assert main.Conditions == [TOCBootstrap(), TOCAllowLoadGameType(frozenset({TOCGameType.Standard}))]
    assert core.should_load(FOREVER)
    assert main.should_load(STANDARD)
    assert not main.should_load(FOREVER)
    assert toc.can_load_addon(FOREVER) == (True, TOCAddonLoadError.Success)


def test_bootstrap_directive_is_a_variant(bootstrap_path: Path):
    toc = TOCFile(bootstrap_path)
    assert str(toc.Title) == "My Addon"
    assert str(toc.get_directive("Title", FOREVER)) == "My Addon Boot"
    assert [n.Conditions for n in toc.get_directive_variants("Title")] == [None, [TOCBootstrap()]]


def test_bootstrap_export_has_no_arguments():
    assert TOCBootstrap().export(add_newline=False) == "[Bootstrap]"
    assert parse_file_line(1, "Core.lua [Bootstrap]").FileEntry.export() == "Core.lua [Bootstrap]"


@pytest.mark.parametrize("value, env", [("global", TOCAddonEnvironment.Global), ("Secure", TOCAddonEnvironment.Secure)])
def test_load_into_environment_parses_and_never_gates(value: str, env: TOCAddonEnvironment):
    entry = parse_file_line(1, f"Init.lua\t\t[AllowLoadGameType standard] [LoadIntoEnvironment {value}]").FileEntry
    assert entry.Conditions == [TOCAllowLoadGameType(frozenset({TOCGameType.Standard})), TOCLoadIntoEnvironment(frozenset({env}))]
    for addon_env in TOCAddonEnvironment:
        assert entry.should_load(TOCEvaluationContext(TOCGameType.Standard, TOCEnvironment.Game, TOCTextLocale.enUS, AddonEnvironment=addon_env))
    assert not entry.should_load(FOREVER)
    assert entry.export() == f"Init.lua [AllowLoadGameType standard] [LoadIntoEnvironment {env}]"


def test_load_into_environment_round_trip_is_byte_exact(tmp_path: Path):
    source = b"## Interface: 120000\n\nRestricted.lua [LoadIntoEnvironment secure]\n"
    path = tmp_path / "LoadInto.toc"
    path.write_bytes(source)
    out = tmp_path / "Out.toc"
    TOCFile(path).export(out)
    assert out.read_bytes() == source
