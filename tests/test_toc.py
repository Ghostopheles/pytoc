import os
import pytest

from pathlib import Path

from pytoc import *
from pytoc.parser import parse_condition, split_file_path_and_conditions

WORKING_DIRECTORY = Path(__file__).resolve().parent


def test_parser():
    file = TOCFile(f"{WORKING_DIRECTORY}/testfile.toc")
    assert file.Interface.Value == [110000, 110105, 11507, 30404, 40402, 50500]
    assert file.Title == "GhostTools"
    assert file.Title.get_translation(TOCTextLocale.frFR) == "GrasTools"
    assert file.Title.get_translation(TOCTextLocale.deDE) == "DieGeistTools"
    assert file.Notes == "A collection of cadaverous tools for the discerning necromancer."
    assert file.UnknownDirectives.get("Bad").Value == "bad:data : ## # ###"
    assert file.SavedVariables == [
        "GhostConfig",
        "GhostData",
        "GhostScanData",
        "GhostSavedProfile",
    ]
    assert file.SavedVariablesPerCharacter == ["GhostEventLog"]
    assert file.SavedVariablesMachine == ["GhostWumbo"]
    assert file.IconTexture == "Interface/AddOns/totalRP3/Resources/policegar"
    assert file.IconAtlas == "ui-debug-tool-icon-large"
    assert file.AddonCompartmentFunc == "GHOST_OnAddonCompartmentClick"
    assert file.AddonCompartmentFuncOnEnter == "GHOST_OnAddonCompartmentEnter"
    assert file.AddonCompartmentFuncOnLeave == "GHOST_OnAddonCompartmentLeave"
    assert file.ExtendedDirectives.get("X-Website") == "https://ghst.tools"
    assert file.get_all_addon_file_names() == [
        "Libs/LibStub/LibStub.lua",
        "Libs/CallbackHandler-1.0/CallbackHandler-1.0.xml",
        "Libs/LibDataBroker-1.1/LibDataBroker-1.1.lua",
        "Libs/LibDBIcon-1.0/LibDBIcon-1.0/lib.xml",
        "Libs/FAIAP.lua",
        "GhostTools.lua",
        "GhostAddonCompartment.lua",
        "Experiments/Experiments.lua",
        "Experiments/EventLog.lua",
        "Core/ConsoleScripts.lua",
        "Core/EventListener.lua",
        "Core/ErrorHandler.lua",
        "Core/Global.lua",
        "Core/SlashCommands.lua",
        "Core/Macros.lua",
        "Core/Coroutines.lua",
        "Core/Mixins.lua",
        "[Family]/FamilyFile.lua",
        "[Game]/UIKerning.lua",
        "ClassicOnly.lua [AllowLoadGameType classic]",
    ]
    assert file.DefaultState == None
    assert file.OnlyBetaAndPTR == None
    assert file.LoadWith == None
    assert file.LoadManagers == None
    assert file.LoadFirst == None
    with pytest.raises(FileNotFoundError):
        TOCFile("bad/file/path")

    required_deps = ["Blackjack", "Advanced_Scrolling_Combat_Text", "Meorawr"]
    optional_deps = ["totalRP3", "KethoDoc", "LibAdvFlight-1.0", "LibSmokeSignal-1.0", "BugGrabber", "Warmup"]

    for dep in required_deps:
        assert dep in file.Dependencies

    for dep in optional_deps:
        assert dep in file.OptionalDeps

    assert bool(file.UseSecureEnvironment) == True

    assert file.Group == "GhostTools"

    assert file.Category == "Roleplay"
    assert file.Category.get_translation("enUS") == "Roleplay"
    assert file.Category.get_translation("deDE") == "Rollenspiel"
    assert file.Category.get_translation("esES") == "Juego de rol"
    assert file.Category.get_translation("esMX") == "Juego de rol"
    assert file.Category.get_translation("frFR") == "Jeu de rôle"
    assert file.Category.get_translation("itIT") == "Gioco di Ruolo"
    assert file.Category.get_translation("koKR") == "롤플레잉"
    assert file.Category.get_translation("ptBR") == "Interpretação de Papel"
    assert file.Category.get_translation("ruRU") == "Ролевая игра"
    assert file.Category.get_translation("zhCN") == "角色扮演"
    assert file.Category.get_translation("zhTW") == "角色扮演"


def test_roundtrip_byte_identical():
    src = WORKING_DIRECTORY / "testfile.toc"
    dst = WORKING_DIRECTORY / "test_roundtrip_output.toc"
    toc = TOCFile(src)
    toc.export(dst, overwrite=True)
    with open(src, encoding="utf-8") as a, open(dst, encoding="utf-8") as b:
        assert a.read() == b.read()
    dst.unlink()


def test_roundtrip_after_mutation_preserves_other_lines():
    src = WORKING_DIRECTORY / "testfile.toc"
    dst = WORKING_DIRECTORY / "test_mutated_output.toc"
    toc = TOCFile(src)
    toc.Author = TOCLocalizedDirectiveValue("NewAuthor")
    toc.export(dst, overwrite=True)

    with open(src, encoding="utf-8") as a:
        original_lines = a.readlines()
    with open(dst, encoding="utf-8") as b:
        new_lines = b.readlines()

    assert len(original_lines) == len(new_lines)
    for i, (orig, new) in enumerate(zip(original_lines, new_lines)):
        if orig.startswith("## Author:"):
            assert new == "## Author: NewAuthor\n"
        else:
            assert orig == new, f"line {i} unexpectedly changed"
    dst.unlink()


EXPORT_PATH = WORKING_DIRECTORY / "test_output.toc"


def test_export():
    toc = TOCFile()
    toc.Interface = TOCListValue("120001", [120001])
    toc.Author = TOCLocalizedDirectiveValue("Ghost")
    toc.Title = TOCLocalizedDirectiveValue(
        "GhostTools",
        {TOCTextLocale.frFR: "GrasTools", TOCTextLocale.deDE: "DieGeistTools"},
    )
    toc.Category = TOCLocalizedDirectiveValue(
        "Roleplay",
        {TOCTextLocale.deDE: "Rollenspiel", TOCTextLocale.koKR: "롤플레잉", TOCTextLocale.zhTW: "角色扮演"},
    )
    toc.OnlyBetaAndPTR = TOCBoolType("1", True)
    toc.DefaultState = TOCBoolType("1", True)
    toc.add_file("file1.lua")
    toc.add_file("file2.xml")

    overwrite = True
    toc.export(EXPORT_PATH, overwrite)
    assert os.path.exists(EXPORT_PATH)


def test_read_export():
    toc = TOCFile(EXPORT_PATH)
    assert toc.Interface == 120001
    assert toc.Author == "Ghost"
    assert toc.Title == "GhostTools"
    assert toc.Title.get_translation(TOCTextLocale.frFR) == "GrasTools"
    assert toc.Title.get_translation(TOCTextLocale.deDE) == "DieGeistTools"
    assert toc.Category == "Roleplay"
    assert toc.Category.get_translation("deDE") == "Rollenspiel"
    assert toc.Category.get_translation("koKR") == "롤플레잉"
    assert toc.Category.get_translation("zhTW") == "角色扮演"
    assert toc.Category.get_translation("frFR") is None
    assert toc.OnlyBetaAndPTR == True
    assert toc.DefaultState == True
    assert toc.get_raw_files() == ["file1.lua", "file2.xml"]


def test_addon_loading():
    ctx = TOCEvaluationContext(TOCGameType.Wowhack, TOCEnvironment.Game, TOCTextLocale.enUS)
    assert ctx.LoadedAddons == {}

    addon_name = "Dragon"
    assert not ctx.is_addon_loaded(addon_name)

    ctx.load_addon(addon_name)
    assert ctx.is_addon_loaded(addon_name)

    ctx.unload_addon(addon_name)
    assert not ctx.is_addon_loaded(addon_name)


def test_ctx_family():
    ctx = TOCEvaluationContext(TOCGameType.Wowhack, TOCEnvironment.Game, TOCTextLocale.enUS)
    assert ctx.Family == TOCFamily.Mainline

    ctx.GameType = TOCGameType.Mists
    assert ctx.Family == TOCFamily.Classic


def discover_toc_files(path: Path) -> list[Path]:
    toc_files = []
    for root, _, files in path.walk():
        for file in files:
            if file.endswith(".toc"):
                toc_path = Path(root) / file
                toc_files.append(toc_path)

    return toc_files


def test_blizzard_ui_conformance(tmp_path: Path):
    ui_source_path = Path("wow-ui-source") / "Interface"
    if not ui_source_path.exists():
        env_path = os.getenv("WOW_UI_SOURCE_PATH")
        if env_path is None:
            pytest.skip("wow-ui-source not present and WOW_UI_SOURCE_PATH not set")
        ui_source_path = Path(env_path) / "Interface"

    if not ui_source_path.exists():
        pytest.skip(f"UI source path does not exist: {ui_source_path}")

    failures = []
    out = tmp_path / "RoundTrip.toc"

    toc_files = discover_toc_files(ui_source_path)
    assert toc_files, f"no TOC files found under {ui_source_path}"
    for file in toc_files:
        try:
            toc = TOCFile(file)
        except Exception as e:
            failures.append((file, e))
            continue

        toc.export(out, overwrite=True)
        if out.read_bytes() != file.read_bytes():
            failures.append((file, "round-trip output differs from source"))

        for node in toc._AST.Lines:
            if isinstance(node, TOCDirectiveLine):
                conditions = list(node.Conditions or [])
                if isinstance(node.Value, TOCCondition):
                    conditions.append(node.Value)
            elif isinstance(node, TOCFileEntryLine):
                conditions = node.FileEntry.Conditions or []
                _, condition_texts = split_file_path_and_conditions(node.RawText)
                unparsed = [text for text in condition_texts if parse_condition(text) is None]
                if unparsed:
                    failures.append((file, f"line {node.LineNumber + 1}: unrecognised conditions {unparsed}"))
            else:
                continue
            for condition in conditions:
                unresolved = [v for v in condition.Values if type(v) is str]
                if unresolved:
                    failures.append((file, f"line {node.LineNumber + 1}: unresolved {condition.ExportName} values {unresolved}"))

    assert not failures, failures


def test_addon_load_conditions():
    ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, TOCTextLocale.enUS)

    toc = TOCFile()

    toc.AllowLoadGameType = TOCAllowLoadGameType({TOCGameType.Wowhack})
    can_load, err = toc.can_load_addon(ctx)
    assert (not can_load) and (err == TOCAddonLoadError.WrongGameType), err.name

    toc.AllowLoad = TOCAllowLoad({TOCEnvironment.Both})
    toc.AllowLoadGameType = TOCAllowLoadGameType({TOCGameType.Mainline})
    toc.AllowLoadTextLocale = TOCAllowLoadTextLocale({TOCTextLocale.enUS})

    can_load, err = toc.can_load_addon(ctx)
    assert can_load, err.name

    dep_name = "Blackjack"
    dep_required = True
    toc.add_dependency(dep_name, dep_required)

    can_load, err = toc.can_load_addon(ctx)
    assert (not can_load) and (err == TOCAddonLoadError.MissingDependency), err.name

    ctx.load_addon(dep_name)
    can_load, err = toc.can_load_addon(ctx)
    assert can_load, err.name


def test_plain_file_entry():
    ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, TOCTextLocale.enUS)

    path = "Dragon/Dragon.lua"
    file = TOCFileEntry(path)
    assert str(file) == path
    assert file.resolve_path(ctx) == path
    assert file.should_load(ctx)
    assert file.export() == path


def test_variable_file_entry():
    ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, TOCTextLocale.enUS)

    path = "[Family]/Dragon.lua"
    file = TOCFileEntry(path)
    assert str(file) == path
    assert file.resolve_path(ctx) == f"{TOCFamily.Mainline}/Dragon.lua"
    assert file.should_load(ctx)
    assert file.export() == path


def test_conditional_file_entry():
    ctx = TOCEvaluationContext(TOCGameType.Wowhack, TOCEnvironment.Game, TOCTextLocale.enUS)

    path = "[Family]/Dragon.lua"
    conditions = [TOCAllowLoadGameType({TOCGameType.Plunderstorm}), TOCAllowLoadEnvironment({TOCAddonEnvironment.Global})]
    file = TOCFileEntry(path, conditions)
    assert str(file) == path
    assert file.resolve_path(ctx) == f"{TOCFamily.Mainline}/Dragon.lua"
    assert not file.should_load(ctx)
    assert file.export() == "[Family]/Dragon.lua [AllowLoadGameType plunderstorm] [AllowLoadEnvironment Global]"


def test_textlocale_file_entry():
    ctx = TOCEvaluationContext(TOCGameType.Mists, TOCEnvironment.Game, TOCTextLocale.enUS)

    path = "[TextLocale]/Dragon.lua"
    file = TOCFileEntry(path)
    assert str(file) == path
    assert file.resolve_path(ctx) == f"{TOCTextLocale.enUS}/Dragon.lua"
    assert file.should_load(ctx)
    assert file.export() == path


@pytest.mark.parametrize(
    "locale, region, expected",
    [
        (TOCTextLocale.enUS, TOCRegion.EU, TOCTextLocale.enGB),
        (TOCTextLocale.enGB, TOCRegion.EU, TOCTextLocale.enGB),
        (TOCTextLocale.ptBR, TOCRegion.EU, TOCTextLocale.ptPT),
        (TOCTextLocale.ptPT, TOCRegion.EU, TOCTextLocale.ptPT),
        (TOCTextLocale.enUS, TOCRegion.NA, TOCTextLocale.enUS),
        (TOCTextLocale.enGB, TOCRegion.NA, TOCTextLocale.enUS),
        (TOCTextLocale.ptBR, TOCRegion.NA, TOCTextLocale.ptBR),
        (TOCTextLocale.ptPT, TOCRegion.NA, TOCTextLocale.ptBR),
        (TOCTextLocale.deDE, TOCRegion.EU, TOCTextLocale.deDE),
        (TOCTextLocale.koKR, TOCRegion.KR, TOCTextLocale.koKR),
    ],
)
def test_regional_textlocale_file_entry(locale: TOCTextLocale, region: TOCRegion, expected: TOCTextLocale):
    ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, locale, Region=region)

    path = "Locales/[RegionalTextLocale].lua"
    file = TOCFileEntry(path)
    assert file.resolve_path(ctx) == f"Locales/{expected}.lua"
    assert file.export() == path


def test_regional_textlocale_requires_region():
    ctx = TOCEvaluationContext(TOCGameType.Mainline, TOCEnvironment.Game, TOCTextLocale.enUS)

    with pytest.raises(ValueError, match="Region"):
        TOCFileEntry("Locales/[RegionalTextLocale].lua").resolve_path(ctx)
    assert TOCFileEntry("Locales/[TextLocale].lua").resolve_path(ctx) == "Locales/enUS.lua"
