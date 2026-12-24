"""Checkup: one verdict for the computer and a prefix, only what needs
attention in detail, and a fault that follows from another listed under it."""
import json
import os
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from affinity_manager import checkup, registry, startcheck
from affinity_manager.checkup import BAD, GOOD, NOTE, UNSURE, Checkup, Item, Section
from affinity_manager.setup import checks
from affinity_manager.setup.engine import State, Status, ordered

ALL_OK = {c.key: Status(State.OK, "there") for c in checks.components()}


def results(**changed):
    states = {**ALL_OK, **{k.replace("_", "-"): v for k, v in changed.items()}}
    return [(c, states[c.key]) for c in ordered(checks.components())]


@pytest.fixture
def prefix(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "manager_dir", lambda: tmp_path / "meta")
    p = tmp_path / "Everyday"
    (p / "drive_c").mkdir(parents=True)
    (p / "dosdevices").mkdir()
    (p / "system.reg").write_text("WINE REGISTRY Version 2\n")
    return p


def section(prefix, **changed):
    return checkup.prefix_section("Everyday", prefix, results=results(**changed))


def test_every_component_says_what_its_trouble_does_to_affinity():
    assert set(checkup.EFFECTS) == {c.key for c in checks.components()}


def test_all_well_is_one_sentence_and_no_cards(prefix):
    made = Checkup("now", "Everyday", [section(prefix)])
    assert made.verdict == "Nothing is wrong" and made.level == GOOD
    assert not made.at(BAD) and not made.at(NOTE)


def test_what_is_missing_for_want_of_wine_is_listed_under_wine(prefix):
    gone = Status(State.MISSING, "missing")
    s = section(prefix, wine=gone, dotnet48=gone, affinity=gone, loader=gone)
    bad = [i for i in s.items if i.level == BAD]
    assert [i.key for i in bad] == ["wine"]
    assert set(bad[0].then_also) == {".NET Framework 4.8", "Affinity", "Affinity on Linux loader"}
    assert Checkup("now", "Everyday", [s]).verdict == "1 thing to put right"


def test_something_broken_is_its_own_problem_whatever_else_is_missing(prefix):
    s = section(prefix, wine=Status(State.MISSING, "missing"),
                fonts=Status(State.BROKEN, "32 not registered"))
    assert [i.key for i in s.items if i.level == BAD] == ["wine", "fonts"]


def test_an_optional_piece_that_is_off_is_fine_and_an_update_is_a_suggestion(prefix):
    s = section(prefix, native_images=Status(State.OFF, "not made"),
                loader=Status(State.OUTDATED, "1.2.0", available="1.2.1"))
    levels = {i.key: i.level for i in s.items}
    assert levels["native-images"] == GOOD and levels["loader"] == NOTE
    loader = next(i for i in s.items if i.key == "loader")
    assert loader.button == "Update" and loader.fix == "loader" and "1.2.1" in loader.found
    assert Checkup("now", "x", [s]).verdict == "Nothing is wrong. 1 suggestion"


def test_no_button_for_what_the_manager_cannot_do(prefix):
    s = section(prefix, affinity=Status(State.MISSING, "missing", action=False))
    item = next(i for i in s.items if i.key == "affinity")
    assert item.level == BAD and not item.fix and not item.button and item.remedy


def test_an_appimage_install_is_not_told_to_repair_what_the_appimage_brings(prefix, monkeypatch):
    monkeypatch.setattr(checkup.appimage, "inspect",
                        lambda p: types.SimpleNamespace(kind=checkup.appimage.LINKED))
    s = section(prefix, loader=Status(State.BROKEN, "differs"),
                opencl=Status(State.OK, "no driver", advice=checks.OPENCL_OFF))
    levels = {i.key: i.level for i in s.items}
    assert levels["loader"] == GOOD and levels["opencl"] == NOTE
    assert not any(i.fix for i in s.items)


def test_a_prefix_whose_folder_is_gone_is_one_problem(tmp_path):
    s = checkup.prefix_section("Gone", tmp_path / "gone")
    assert [i.key for i in s.items] == ["prefix"] and s.items[0].level == BAD


def saved_start(prefix, state):
    report = startcheck.Report(str(prefix), "2026-12-24T10:00:00", findings=[
        startcheck.Finding("Loader", state, "The loader is loaded.")])
    return startcheck.save(report, registry.manager_dir() / "startchecks")


def test_the_last_start_is_a_record_and_a_later_start_makes_its_problem_a_question(prefix):
    assert checkup.last_start(prefix).items[0].level == UNSURE        # never done
    saved = saved_start(prefix, startcheck.PROBLEM)
    s = checkup.last_start(prefix)
    assert s.items[0].level == BAD and "2026-12-24 10:00" in s.items[0].found
    log = prefix / "drive_c/users/me/AppData/Roaming/Affinity/Affinity/3.0/Log.txt"
    log.parent.mkdir(parents=True)
    log.write_text("x")
    later = saved.stat().st_mtime + 3600
    os.utime(log, (later, later))
    assert checkup.last_start(prefix).items[0].level == UNSURE


# ── the computer ─────────────────────────────────────────────────────────────

def test_fast_locks_on_off_and_not_in_the_kernel(tmp_path):
    device, modules = tmp_path / "ntsync", tmp_path / "mods"
    assert "not in this kernel" in checkup.ntsync_item(device, modules).found
    (modules / "kernel/drivers/misc").mkdir(parents=True)
    (modules / "kernel/drivers/misc/ntsync.ko.zst").write_text("")
    item = checkup.ntsync_item(device, modules)
    assert item.level == NOTE and item.command.startswith("sudo modprobe ntsync")
    device.write_text("")
    assert checkup.ntsync_item(device, modules).level == GOOD


@pytest.mark.parametrize("free, level", [(0.5, BAD), (5, NOTE), (60, GOOD)])
def test_disk_space(tmp_path, free, level):
    usage = lambda _p: types.SimpleNamespace(free=int(free * checkup.GB))
    # The base folder may not be made yet: its nearest parent is asked.
    assert checkup.room_item(tmp_path / "not" / "yet", usage).level == level


def test_a_missing_vulkan_driver_is_wrong_and_comes_with_its_command(monkeypatch, host_has_every_library):
    card = checkup.gpus.Gpu("0000:01:00.0", "1002", "73bf", "amdgpu", True, False, "AMD card")
    monkeypatch.setattr(checkup.hostlibs, "vulkan_missing", host_has_every_library.vulkan_missing)
    monkeypatch.setattr(checkup.hostlibs, "icd_names", lambda dirs=None: ["lvp_icd.x86_64.json"])
    graphics, vulkan = checkup.graphics_items([card], "pacman")
    assert graphics.level == GOOD and vulkan.level == BAD
    assert vulkan.command == "sudo pacman -S --needed vulkan-radeon"


def test_no_display_is_not_called_wrong_over_ssh():
    assert checkup.system_item({}).level == UNSURE
    assert checkup.system_item({"DISPLAY": ":0"}).level == GOOD


# ── as text, and the terminal command ────────────────────────────────────────

def sample():
    return Checkup("now", "Everyday", [
        Section("This computer", [
            Item("ntsync", "Fast locks", NOTE, "off", "Slower.", "Load it:", "sudo modprobe ntsync"),
            Item("room", "Disk space", GOOD, "60G free")]),
        Section("Everyday", [Item("wine", "Wine", BAD, "missing", "Affinity cannot start.",
                                  fix="wine", button="Install", then_also=["Core fonts"])])])


def test_the_text_leads_with_the_verdict_then_the_worst():
    text = checkup.as_text(sample())
    assert text.splitlines()[1] == "1 thing to put right, and 1 suggestion."
    assert text.index("✕ Wine") < text.index("▲ Fast locks") < text.index("● Disk space")
    assert "sudo modprobe ntsync" in text and "Then also: Core fonts." in text
    assert "In the manager: Install, on the Wine row." in text


@pytest.fixture
def two(prefix, tmp_path, monkeypatch):
    reg = registry.Registry(tmp_path / "prefixes.json")
    reg.entries = [{"name": "Everyday", "path": str(prefix)}, {"name": "Trial", "path": str(prefix)}]
    monkeypatch.setattr(checkup.registry, "Registry", lambda: reg)
    monkeypatch.setattr(checkup.defaultentry, "current", lambda: "Trial")
    asked = []
    monkeypatch.setattr(checkup, "make", lambda name="", path=None, options=None:
                        asked.append(name) or sample())
    return asked


def test_the_command_takes_the_default_a_name_or_all(two, capsys):
    assert checkup.main([]) == 1                    # something is wrong: a script can ask
    assert checkup.main(["everyday"]) == 1 and checkup.main(["--all"]) == 1
    assert two == ["Trial", "Everyday", "Everyday", "Trial"]
    capsys.readouterr()
    checkup.main(["--json"])
    assert json.loads(capsys.readouterr().out)[0]["verdict"].startswith("1 thing")
    with pytest.raises(SystemExit, match="Everyday, Trial"):
        checkup.main(["Nope"])


def test_the_command_opens_no_window(monkeypatch):
    import AffinityLinuxManager as app
    monkeypatch.setattr(sys, "argv", ["x", "checkup", "--all"])
    monkeypatch.setattr(app.checkup, "main", lambda argv: ("asked", argv))
    monkeypatch.setattr(app, "QApplication", None)
    assert app.main() == ("asked", ["--all"])


# ── the window ───────────────────────────────────────────────────────────────

@pytest.fixture
def window(two, monkeypatch):
    from PyQt6.QtWidgets import QApplication

    from affinity_manager import checkupview
    qapp = QApplication.instance() or QApplication([])
    d = checkupview.CheckupDialog(None, [{"name": "Everyday", "path": "/x"}], "Everyday", dict)
    d._thread.wait(5000)
    qapp.processEvents()
    d.show_result(sample())
    yield d
    d.close()


def buttons(d):
    from PyQt6.QtWidgets import QPushButton
    return {b.text(): b for b in d.findChildren(QPushButton)}


def test_the_window_shows_the_verdict_and_asks_for_the_fix(window):
    asked = []
    window.fix_requested.connect(lambda name, key: asked.append((name, key)))
    assert window.verdict.text() == "1 thing to put right, and 1 suggestion"
    buttons(window)["Install Wine"].click()
    assert asked == [("Everyday", "wine")] and not window.isVisible()


def test_what_is_fine_is_folded_away_while_there_is_something_to_do(window):
    assert "▸ 1 fine" in buttons(window)
    window.show_result(Checkup("now", "Everyday", [Section("This computer", [
        Item("room", "Disk space", GOOD, "60G free")])]))
    assert "▾ 1 fine" in buttons(window)


def test_while_the_manager_is_busy_nothing_can_be_started(window):
    window.busy = True
    window.show_result(sample())
    assert not buttons(window)["Install Wine"].isEnabled() and not window.start.isEnabled()
