"""Tests for the directive attribute layer: descriptors, arbitrary directives, and translations."""

import pytest

from pytoc import TOCFile, TOC_DIRECTIVES, TOCTextLocale, TOCDirectiveDescriptor


class TestDescriptorRegistryConformance:
    """The TOCFile class body and TOC_DIRECTIVES are separate hand-maintained lists; they must agree."""

    def test_every_registered_directive_has_a_descriptor(self):
        declared = {name for name, value in vars(TOCFile).items() if isinstance(value, TOCDirectiveDescriptor)}
        assert declared == set(TOC_DIRECTIVES)

    def test_descriptor_names_match_their_attribute_names(self):
        for name, value in vars(TOCFile).items():
            if isinstance(value, TOCDirectiveDescriptor):
                assert value.Name == name

    def test_descriptor_accessed_on_the_class_returns_itself(self):
        assert isinstance(TOCFile.Interface, TOCDirectiveDescriptor)
        assert TOCFile.Interface.Spec is TOC_DIRECTIVES["Interface"]

    def test_mismatched_descriptor_name_is_rejected_at_class_creation(self):
        with pytest.raises(TypeError, match="must match"):

            class Bad(TOCFile):
                Notes = TOCDirectiveDescriptor("Title")

    def test_unregistered_directive_name_is_rejected_at_class_creation(self):
        with pytest.raises(KeyError, match="NotARealDirective"):

            class Bad(TOCFile):
                NotARealDirective = TOCDirectiveDescriptor("NotARealDirective")


class TestDeletion:
    def test_del_removes_a_directive(self):
        toc = TOCFile()
        toc.Interface = 120100
        del toc.Interface
        assert toc.Interface is None

    def test_del_on_absent_directive_is_a_noop(self):
        toc = TOCFile()
        del toc.Interface
        assert toc.Interface is None


class TestArbitraryDirectives:
    def test_unknown_attribute_writes_a_directive(self, tmp_path):
        toc = TOCFile()
        toc.MyCustomThing = "value"
        assert toc.MyCustomThing == "value"

        out = tmp_path / "custom.toc"
        toc.export(out, overwrite=True)
        assert "## MyCustomThing: value\n" in out.read_text(encoding="utf-8")

    def test_unknown_directive_roundtrips(self, tmp_path):
        toc = TOCFile()
        toc.MyCustomThing = "value"
        out = tmp_path / "custom.toc"
        toc.export(out, overwrite=True)

        reread = TOCFile(out)
        assert reread.get_directive("MyCustomThing") == "value"
        assert reread.UnknownDirectives["MyCustomThing"] == "value"

    def test_set_directive_handles_non_identifier_names(self, tmp_path):
        toc = TOCFile()
        toc.set_directive("X-Website", "https://ghst.tools")
        assert toc.ExtendedDirectives["X-Website"] == "https://ghst.tools"

        out = tmp_path / "ext.toc"
        toc.export(out, overwrite=True)
        assert "## X-Website: https://ghst.tools\n" in out.read_text(encoding="utf-8")

    def test_set_directive_replaces_rather_than_appends(self):
        toc = TOCFile()
        toc.MyCustomThing = "first"
        toc.MyCustomThing = "second"
        assert toc.MyCustomThing == "second"
        assert len(toc._AST.Lines) == 1

    def test_set_directive_routes_known_names_through_coercion(self):
        toc = TOCFile()
        toc.set_directive("Interface", "110000, 110105")
        assert list(toc.Interface) == [110000, 110105]

    def test_set_directive_resolves_aliases(self):
        toc = TOCFile()
        toc.set_directive("RequiredDeps", "LibFoo")
        assert "LibFoo" in toc.Dependencies

    def test_remove_directive(self):
        toc = TOCFile()
        toc.MyCustomThing = "value"
        toc.remove_directive("MyCustomThing")
        assert toc.get_directive("MyCustomThing") is None

    def test_none_removes_an_arbitrary_directive(self):
        toc = TOCFile()
        toc.MyCustomThing = "value"
        toc.MyCustomThing = None
        assert toc.get_directive("MyCustomThing") is None

    def test_del_removes_an_arbitrary_directive(self):
        toc = TOCFile()
        toc.MyCustomThing = "value"
        del toc.MyCustomThing
        assert toc.get_directive("MyCustomThing") is None

    def test_arbitrary_directives_land_before_the_file_list(self):
        from pytoc import TOCDirectiveLine, TOCFileEntryLine

        toc = TOCFile()
        toc.add_file("file1.lua")
        toc.MyCustomThing = "value"

        lines = toc._AST.Lines
        directives = [i for i, n in enumerate(lines) if isinstance(n, TOCDirectiveLine)]
        files = [i for i, n in enumerate(lines) if isinstance(n, TOCFileEntryLine)]
        assert max(directives) < min(files)

    def test_reading_an_absent_directive_raises(self):
        toc = TOCFile()
        with pytest.raises(AttributeError, match="no directive 'NoSuchThing'"):
            toc.NoSuchThing

    def test_private_attributes_are_not_treated_as_directives(self):
        toc = TOCFile()
        toc._scratch = "internal"
        assert toc._scratch == "internal"
        assert toc.get_directive("_scratch") is None


class TestNearMissGuard:
    def test_wrong_casing_of_a_known_directive_is_rejected(self):
        toc = TOCFile()
        with pytest.raises(AttributeError, match="did you mean 'Interface'"):
            toc.interface = 120100

    def test_lowercase_alias_is_rejected(self):
        toc = TOCFile()
        with pytest.raises(AttributeError, match="did you mean 'Dependencies'"):
            toc.requireddeps = "LibFoo"

    def test_declared_alias_spelling_is_allowed(self):
        toc = TOCFile()
        toc.RequiredDeps = "LibFoo"
        assert "LibFoo" in toc.Dependencies

    def test_genuinely_new_names_are_still_allowed(self):
        toc = TOCFile()
        toc.SomethingBlizzardAddedYesterday = "value"
        assert toc.SomethingBlizzardAddedYesterday == "value"


class TestReadOnlySnapshots:
    def test_extended_directives_mapping_rejects_writes(self):
        toc = TOCFile()
        toc.set_directive("X-Website", "https://ghst.tools")
        with pytest.raises(TypeError):
            toc.ExtendedDirectives["X-Foo"] = "bar"

    def test_unknown_directives_mapping_rejects_writes(self):
        toc = TOCFile()
        toc.MyCustomThing = "value"
        with pytest.raises(TypeError):
            toc.UnknownDirectives["Other"] = "bar"


class TestTranslations:
    def test_set_translation_adds_a_locale_without_touching_the_others(self, tmp_path):
        toc = TOCFile()
        toc.Title = "GhostTools"
        toc.set_translation("Title", TOCTextLocale.deDE, "DieGeistTools")

        assert toc.Title == "GhostTools"
        assert toc.Title.get_translation(TOCTextLocale.deDE) == "DieGeistTools"

        out = tmp_path / "loc.toc"
        toc.export(out, overwrite=True)
        text = out.read_text(encoding="utf-8")
        assert "## Title: GhostTools\n" in text
        assert "## Title-deDE: DieGeistTools\n" in text

    def test_set_translation_updates_an_existing_locale(self):
        toc = TOCFile()
        toc.Title = "GhostTools"
        toc.set_translation("Title", TOCTextLocale.deDE, "Erste")
        toc.set_translation("Title", TOCTextLocale.deDE, "Zweite")
        assert toc.Title.get_translation(TOCTextLocale.deDE) == "Zweite"

    def test_set_translation_none_removes_only_that_locale(self):
        toc = TOCFile()
        toc.Title = "GhostTools"
        toc.set_translation("Title", TOCTextLocale.deDE, "DieGeistTools")
        toc.set_translation("Title", TOCTextLocale.deDE, None)

        assert toc.Title == "GhostTools"
        assert toc.Title.get_translation(TOCTextLocale.deDE) is None

    def test_set_translation_accepts_a_locale_string(self):
        toc = TOCFile()
        toc.Title = "GhostTools"
        toc.set_translation("Title", "frFR", "GrasTools")
        assert toc.Title.get_translation(TOCTextLocale.frFR) == "GrasTools"

    def test_set_translation_rejects_an_unknown_locale(self):
        toc = TOCFile()
        toc.Title = "GhostTools"
        with pytest.raises(ValueError, match="Unknown text locale"):
            toc.set_translation("Title", "xxYY", "nope")

    def test_get_translation(self):
        toc = TOCFile()
        toc.Title = "GhostTools"
        toc.set_translation("Title", TOCTextLocale.deDE, "DieGeistTools")
        assert toc.get_translation("Title", TOCTextLocale.deDE) == "DieGeistTools"
        assert toc.get_translation("Title", TOCTextLocale.enUS) == "GhostTools"
        assert toc.get_translation("Title", TOCTextLocale.koKR) is None

    def test_value_set_translation_writes_through(self, tmp_path):
        toc = TOCFile()
        toc.Title = "GhostTools"
        toc.Title.set_translation(TOCTextLocale.frFR, "GrasTools")

        assert toc.Title.get_translation(TOCTextLocale.frFR) == "GrasTools"

        out = tmp_path / "writethrough.toc"
        toc.export(out, overwrite=True)
        assert "## Title-frFR: GrasTools\n" in out.read_text(encoding="utf-8")

    def test_locale_suffixed_name_routes_to_a_single_translation(self):
        toc = TOCFile()
        toc.Title = "GhostTools"
        toc.set_directive("Title-deDE", "DieGeistTools")

        assert toc.Title == "GhostTools"
        assert toc.get_directive("Title-deDE") == "DieGeistTools"

    def test_translations_survive_a_roundtrip(self, tmp_path):
        toc = TOCFile()
        toc.Title = "GhostTools"
        toc.set_translation("Title", TOCTextLocale.deDE, "DieGeistTools")
        toc.set_translation("Title", TOCTextLocale.frFR, "GrasTools")

        out = tmp_path / "loc.toc"
        toc.export(out, overwrite=True)

        reread = TOCFile(out)
        assert reread.Title == "GhostTools"
        assert reread.Title.get_translation(TOCTextLocale.deDE) == "DieGeistTools"
        assert reread.Title.get_translation(TOCTextLocale.frFR) == "GrasTools"


class TestPrivateSavedVariablesAndBindingsFile:
    def test_parsed_from_file(self, tmp_path):
        src = tmp_path / "in.toc"
        src.write_text(
            "## Interface: 120000\n## PrivateSavedVariables: 1\n## BindingsFile: Bindings/MyBindings.xml\n\nFile.lua\n", encoding="utf-8", newline=""
        )

        toc = TOCFile(src)
        assert bool(toc.PrivateSavedVariables) is True
        assert toc.BindingsFile == "Bindings/MyBindings.xml"

    def test_absent_by_default(self):
        toc = TOCFile()
        assert toc.PrivateSavedVariables is None
        assert toc.BindingsFile is None

    def test_written_and_roundtripped(self, tmp_path):
        toc = TOCFile()
        toc.PrivateSavedVariables = True
        toc.BindingsFile = "Bindings.xml"

        out = tmp_path / "out.toc"
        toc.export(out, overwrite=True)
        text = out.read_text(encoding="utf-8")
        assert "## PrivateSavedVariables: " in text
        assert "## BindingsFile: Bindings.xml\n" in text

        reread = TOCFile(out)
        assert bool(reread.PrivateSavedVariables) is True
        assert reread.BindingsFile == "Bindings.xml"

    def test_edit_preserves_positioning(self, tmp_path):
        src = tmp_path / "in.toc"
        src.write_text("## PrivateSavedVariables: 0\n# keep\n## BindingsFile: Old.xml\n\nFile.lua\n", encoding="utf-8", newline="")

        toc = TOCFile(src)
        assert bool(toc.PrivateSavedVariables) is False
        toc.PrivateSavedVariables = True
        toc.BindingsFile = "New.xml"

        out = tmp_path / "out.toc"
        toc.export(out, overwrite=True)
        lines = out.read_text(encoding="utf-8").split("\n")
        assert lines[0].startswith("## PrivateSavedVariables: ")
        assert lines[1:] == ["# keep", "## BindingsFile: New.xml", "", "File.lua", ""]
        assert bool(TOCFile(out).PrivateSavedVariables) is True


class TestMutationPreservesPositioning:
    def test_arbitrary_directive_edit_leaves_other_lines_untouched(self, tmp_path):
        src = tmp_path / "in.toc"
        src.write_text(
            "## Interface: 110000\n# a comment\n## X-Website: https://old.example\n\nFile.lua\n",
            encoding="utf-8",
            newline="",
        )

        toc = TOCFile(src)
        toc.set_directive("X-Website", "https://new.example")

        out = tmp_path / "out.toc"
        toc.export(out, overwrite=True)
        assert out.read_text(encoding="utf-8") == "## Interface: 110000\n# a comment\n## X-Website: https://new.example\n\nFile.lua\n"
