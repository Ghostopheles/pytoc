"""Static contract for the typed directive attributes.

pytest runs this file (every assignment below is a real runtime smoke test) and
pyright checks it (`assert_type` locks the read types). `negatives.py` alongside
covers the assignments that must NOT type-check.
"""

from typing import assert_type

from pytoc import (
    TOCFile,
    TOCBoolType,
    TOCGameType,
    TOCListValue,
    TOCAllowLoad,
    TOCTextLocale,
    TOCEnvironment,
    TOCAllowLoadGameType,
    TOCAllowLoadTextLocale,
    TOCLocalizedDirectiveValue,
)


def test_int_list_directive_accepts_natural_forms():
    toc = TOCFile()
    toc.Interface = 120100
    toc.Interface = [110000, 110105]
    toc.Interface = ["110000", "110105"]
    toc.Interface = "110000, 110105"
    toc.Interface = TOCListValue[int]("120100", [120100])
    assert_type(toc.Interface, TOCListValue[int] | None)
    assert list(toc.Interface or []) == [120100]

    toc.Interface = None
    assert toc.Interface is None


def test_str_list_directive_accepts_natural_forms():
    toc = TOCFile()
    toc.SavedVariables = "GhostConfig, GhostData"
    toc.SavedVariables = ["GhostConfig", "GhostData"]
    toc.SavedVariables = ("GhostConfig",)
    toc.SavedVariables = TOCListValue[str]("GhostConfig", ["GhostConfig"])
    assert_type(toc.SavedVariables, TOCListValue[str] | None)
    assert list(toc.SavedVariables or []) == ["GhostConfig"]


def test_localized_directive_accepts_natural_forms():
    toc = TOCFile()
    toc.Title = "GhostTools"
    assert_type(toc.Title, TOCLocalizedDirectiveValue | None)
    assert toc.Title == "GhostTools"

    toc.Title = TOCLocalizedDirectiveValue("GhostTools", {TOCTextLocale.deDE: "DieGeistTools"})
    assert_type(toc.Author, TOCLocalizedDirectiveValue | None)

    # descriptor reads aren't narrowed by a `is not None` check (every access re-runs
    # __get__), so bind to a local first
    title = toc.Title
    assert title is not None and title.get_translation(TOCTextLocale.deDE) == "DieGeistTools"


def test_bool_directive_accepts_natural_forms():
    toc = TOCFile()
    toc.LoadOnDemand = True
    toc.LoadOnDemand = "1"
    toc.LoadOnDemand = 1
    toc.LoadOnDemand = TOCBoolType("1", True)
    assert_type(toc.LoadOnDemand, TOCBoolType | None)
    assert bool(toc.LoadOnDemand) is True


def test_private_saved_variables_and_bindings_file_accept_natural_forms():
    toc = TOCFile()
    toc.PrivateSavedVariables = True
    toc.PrivateSavedVariables = "1"
    assert_type(toc.PrivateSavedVariables, TOCBoolType | None)
    assert bool(toc.PrivateSavedVariables) is True

    toc.BindingsFile = "Bindings.xml"
    assert_type(toc.BindingsFile, TOCLocalizedDirectiveValue | None)
    assert toc.BindingsFile == "Bindings.xml"


def test_condition_directives_accept_natural_forms():
    toc = TOCFile()

    toc.AllowLoad = TOCEnvironment.Game
    toc.AllowLoad = {TOCEnvironment.Game, TOCEnvironment.Glue}
    toc.AllowLoad = TOCAllowLoad(frozenset({TOCEnvironment.Both}))
    assert_type(toc.AllowLoad, TOCAllowLoad | None)

    toc.AllowLoadGameType = TOCGameType.Classic
    toc.AllowLoadGameType = [TOCGameType.Classic, TOCGameType.Mainline]
    assert_type(toc.AllowLoadGameType, TOCAllowLoadGameType | None)

    toc.AllowLoadTextLocale = TOCTextLocale.enUS
    assert_type(toc.AllowLoadTextLocale, TOCAllowLoadTextLocale | None)


def test_read_types_survive_a_roundtrip(tmp_path):
    toc = TOCFile()
    toc.Interface = 120100
    toc.Title = "GhostTools"
    toc.LoadOnDemand = True

    out = tmp_path / "typed.toc"
    toc.export(out, overwrite=True)

    reread = TOCFile(out)
    assert_type(reread.Interface, TOCListValue[int] | None)
    assert_type(reread.Title, TOCLocalizedDirectiveValue | None)
    assert_type(reread.LoadOnDemand, TOCBoolType | None)
    assert list(reread.Interface or []) == [120100]
    assert reread.Title == "GhostTools"
    assert bool(reread.LoadOnDemand) is True
