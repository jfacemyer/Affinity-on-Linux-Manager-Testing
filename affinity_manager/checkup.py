"""Checkup: one answer to "is anything wrong?", for the computer and a prefix.

The state panel lists every component of a prefix, right or wrong. Checkup
starts at the other end: a verdict, then only what needs attention, each with
what was found, what it does to Affinity, and what to do. What is fine is
kept to one line apiece, under that.

It adds no checks of its own where the manager has one already. The computer
is read through hostlibs, hosttools and gpus, the prefix through the state
panel's components (setup.checks), and the last start through the saved Start
and check. What it adds is putting them together: a component that is missing
only because the one it builds on is missing is listed under that one ("Then
also"), so one missing piece reads as one problem.

Reading only: nothing is started, written or downloaded. No Qt here, so the
same checkup is the window (checkupview), the text printed by

    AffinityLinuxManager.py checkup [PREFIX] [--all] [--json]

and part of the Report a problem file.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import (
    affinityupdate,
    appimage,
    defaultentry,
    gpus,
    hostlibs,
    hosttools,
    probe,
    registry,
    startcheck,
)
from .setup import checks
from .setup.engine import Component, Context, State, Status, survey

# Fine; worth a look, but Affinity works; wrong; cannot tell.
GOOD, NOTE, BAD, UNSURE = "good", "note", "bad", "unsure"
MARKS = {GOOD: "●", NOTE: "▲", BAD: "✕", UNSURE: "?"}

COMPUTER = "This computer"
LAST_START = "The last start"

GB = 1024 ** 3
ROOM_NOTE = 10 * GB         # a new prefix is 5 to 6 GB, and its downloads about 2
ROOM_BAD = 1 * GB           # Affinity itself writes caches and recovery files


@dataclass
class Item:
    key: str
    title: str
    level: str
    found: str                      # what is there
    effect: str = ""                # what it does to Affinity, when not GOOD
    remedy: str = ""                # what to do about it, in words
    command: str = ""               # for a terminal, when that is the remedy
    fix: str = ""                   # the component the manager can put right itself
    button: str = ""                # the fix's word: "Repair", "Install"
    then_also: list[str] = field(default_factory=list)     # titles waiting on this one


@dataclass
class Section:
    title: str
    items: list[Item]


@dataclass
class Checkup:
    made: str
    prefix: str                     # its name, or "" for the computer alone
    sections: list[Section]

    def at(self, level: str) -> list[Item]:
        return [i for s in self.sections for i in s.items if i.level == level]

    @property
    def level(self) -> str:
        return BAD if self.at(BAD) else NOTE if self.at(NOTE) else GOOD

    @property
    def verdict(self) -> str:
        bad, notes = len(self.at(BAD)), len(self.at(NOTE))
        suggestions = f"{notes} suggestion{'' if notes == 1 else 's'}"
        if bad:
            return (f"{bad} thing{'' if bad == 1 else 's'} to put right"
                    + (f", and {suggestions}" if notes else ""))
        return f"Nothing is wrong. {suggestions.capitalize()}" if notes else "Nothing is wrong"


# What each component's trouble does to Affinity, as the person using it
# would see it. tests/test_checkup.py keeps this complete.
EFFECTS = {
    "wine": "Affinity cannot start.",
    "dpi": "Affinity's interface is drawn larger or smaller than the rest of the desktop.",
    "dotnet48": "Affinity cannot start: it is a .NET application.",
    "vcrun2022": "Affinity cannot start, or closes at once.",
    "fonts": "Interface text is drawn in the wrong face, or as boxes.",
    "winver": "Affinity, or its installer, may refuse to run.",
    "renderer": "Menus and pop-ups can come up black.",
    "colors": "File pickers and message boxes do not match Affinity's.",
    "crypt32": "Secure connections fail: the sign-in, updates and downloads inside Affinity.",
    "display": "The window fixes do not apply: menus and panels can misplace themselves.",
    "gpu": "Affinity runs on another graphics card than the one chosen.",
    "winmetadata": "The Canva sign-in does not come back, and double-clicked documents do not open.",
    "winrt-facades": "The main window is black after signing in.",
    "affinity": "There is no Affinity to start.",
    "webview2": "Affinity's Help window is empty.",
    "native-images": "Affinity is slower to warm up after it starts.",
    "signin": "Affinity asks for a Canva account before it can be used.",
    "vkd3d-proton": "The machine-learning tools (Select Subject and the like) fail or are missing.",
    "loader": "The fixes to Affinity's own code do not run.",
    "document-title": "The menu bar does not name the active document.",
    "launcher": "Documents do not open from the file manager, and the sign-in does not come back.",
    "opencl": "Filters and adjustments run on the processor, which is slower.",
    "desktop": "The menu's Affinity and double-clicked documents may open another prefix.",
}


# ── the computer ─────────────────────────────────────────────────────────────

def _os_name(os_release: Path = Path("/etc/os-release")) -> str:
    try:
        for line in os_release.read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "Linux"


def system_item(env=None) -> Item:
    env = os.environ if env is None else env
    desktop, session = env.get("XDG_CURRENT_DESKTOP", ""), env.get("XDG_SESSION_TYPE", "")
    found = ", ".join(p for p in (_os_name(), f"Linux {platform.release()}",
                                  " on ".join(x for x in (desktop, session) if x)) if p)
    problem = hostlibs.glibc_problem(hostlibs._RUNNING, (2, 35))
    if problem:
        return Item("system", "System", BAD, problem, "Wine, and so Affinity, cannot start.",
                    "It needs a newer release of the distribution.")
    if not env.get("DISPLAY"):
        # A terminal over SSH has none either, and there it means nothing.
        return Item("system", "System", UNSURE, f"{found}; no X display is set here",
                    "Affinity's windows need X11, or Xwayland on a Wayland desktop.",
                    "In a terminal on the desktop itself this is worth looking into: "
                    "install or switch on Xwayland.")
    return Item("system", "System", GOOD, found)


def graphics_items(cards: list[gpus.Gpu], fam: str | None) -> list[Item]:
    out = [Item("graphics", "Graphics", GOOD, "; ".join(g.label for g in cards)) if cards else
           Item("graphics", "Graphics", NOTE, "the kernel reports no graphics card",
                "Affinity draws on the processor, very slowly.",
                "Normal in a virtual machine. Otherwise the card's kernel driver is not loaded.")]
    gone = hostlibs.vulkan_missing(cards)
    if gone:
        run = hostlibs.command(gone, fam) or ""
        out.append(Item("vulkan", "Vulkan driver", BAD, f"{hostlibs.names(gone)} is not installed",
                        "Affinity draws very slowly, or its window stays black.",
                        "Install it:" if run else "Install it with your graphics driver.", run))
    else:
        out.append(Item("vulkan", "Vulkan driver", GOOD, "installed"))
    return out


def library_items(fam: str | None) -> list[Item]:
    out = []
    for required, level, effect in (
            (True, BAD, ""), (False, NOTE, "")):
        gone = hostlibs.missing(required)
        if not gone:
            continue
        run = hostlibs.command(gone, fam) or ""
        effect = "; ".join(dict.fromkeys(lib.why for lib in gone))
        out.append(Item("libraries" if required else "extra-libraries",
                        "System libraries" if required else "Optional libraries", level,
                        f"{hostlibs.names(gone)} not installed", effect[:1].upper() + effect[1:] + ".",
                        "Install with:" if run else "Install with your distribution's package manager.",
                        run))
    return out or [Item("libraries", "System libraries", GOOD, "all there")]


def tools_item(fam: str | None) -> Item:
    gone = hosttools.missing()
    if not gone:
        return Item("tools", "Tools for installing", GOOD, "all there")
    run = hosttools.command(gone, fam) or ""
    return Item("tools", "Tools for installing", NOTE, f"{hosttools.names(gone)} not installed",
                "An Affinity that is already installed runs without; a new install or some "
                "repairs stop.",
                "Install with:" if run else "Install the way this system adds programs.", run)


NTSYNC = Path("/dev/ntsync")


def ntsync_item(device: Path = NTSYNC, modules: Path | None = None) -> Item:
    """The kernel's Windows-style locks. Measured on an Arc A750 (11.19):
    dragging in Affinity draws 27% more frames with it."""
    title = "Fast locks (NTSync)"
    slower = "Dragging and drawing in Affinity are less smooth."
    if device.exists():
        if os.access(device, os.R_OK):
            return Item("ntsync", title, GOOD, "on")
        return Item("ntsync", title, NOTE, f"{device} is there, but not open to this user", slower,
                    "A newer systemd opens it to everyone at the desk; log out and in after "
                    "updating the system.")
    modules = Path("/lib/modules", platform.release()) if modules is None else modules
    if any((modules / "kernel/drivers/misc").glob("ntsync.ko*")):
        return Item("ntsync", title, NOTE, "in this kernel, but not loaded", slower,
                    "Load it now and at every start:",
                    "sudo modprobe ntsync && echo ntsync | sudo tee /etc/modules-load.d/ntsync.conf")
    return Item("ntsync", title, NOTE, "not in this kernel", slower,
                "Linux 6.14 and later can have it, if the distribution builds it in.")


def room_item(base: Path, usage: Callable = shutil.disk_usage) -> Item:
    where = base
    while not where.exists() and where != where.parent:
        where = where.parent
    try:
        free = usage(where).free
    except OSError as exc:
        return Item("room", "Disk space", UNSURE, f"could not be read: {exc.strerror or exc}")
    found = f"{probe.human_size(free)} free where the prefixes are"
    if free < ROOM_BAD:
        return Item("room", "Disk space", BAD, found,
                    "Affinity can fail to save, or to start.",
                    "Clean, in each prefix, and Manager Files show what can go.")
    if free < ROOM_NOTE:
        return Item("room", "Disk space", NOTE, found, "Not enough for another prefix or a backup.",
                    "Clean, in each prefix, and Manager Files show what can go.")
    return Item("room", "Disk space", GOOD, found)


def computer(base: Path | None = None) -> Section:
    fam = hosttools.family()
    return Section(COMPUTER, [
        system_item(), *graphics_items(gpus.listing(), fam), *library_items(fam),
        tools_item(fam), ntsync_item(), room_item(base or registry.base_dir())])


# ── a prefix ─────────────────────────────────────────────────────────────────

BUTTONS = {State.MISSING: "Install", State.BROKEN: "Repair", State.OUTDATED: "Update"}


def _component_item(comp, st: Status, owned: bool) -> Item:
    detail = st.detail + (f" → {st.available}" if st.available else "")
    effect = EFFECTS.get(comp.key, "")
    if owned and comp.key != "signin":
        # It runs from its AppImage, which brings its own pieces: only what
        # comes from the computer (OpenCL's driver) can be wrong here.
        if st.state is State.OK and st.advice == checks.OPENCL_OFF:
            return Item(comp.key, comp.title, NOTE, detail, effect)
        return Item(comp.key, comp.title, GOOD, "comes with the AppImage")
    if st.state is State.OK:
        if not st.advice:
            return Item(comp.key, comp.title, GOOD, detail)
        return Item(comp.key, comp.title, NOTE, f"{st.advice}: {detail}", effect,
                    "Its row in the state panel has the choices.")
    if st.state is State.OFF:
        return Item(comp.key, comp.title, GOOD, "optional, not installed")
    if st.state is State.UNKNOWN:
        return Item(comp.key, comp.title, UNSURE, detail)
    level = NOTE if st.state is State.OUTDATED else BAD
    if st.state is State.OUTDATED:
        effect = "It works; a newer one is available."
    can = st.action and checks.fixable(comp)
    return Item(comp.key, comp.title, level, detail, effect,
                "" if can or level == NOTE else "The manager cannot do this one from here; the line above says what to do.",
                fix=comp.key if can else "",
                button=(comp.action_label(st) or BUTTONS[st.state]) if can else "")


def fold(results: Sequence[tuple[Component, Status]], items: list[Item]) -> list[Item]:
    """The items with every problem that only follows from another folded
    into the one it follows from: no Wine, and .NET, the fonts and Affinity
    are not five more problems. Results are in install order, so what a
    component builds on has been seen before it."""
    by_key = {i.key: i for i in items}
    root: dict[str, Item] = {}          # a bad component -> the problem it is listed under
    out = []
    for comp, st in results:
        item = by_key[comp.key]
        if item.level != BAD:
            out.append(item)
            continue
        # Only what is missing follows: something there but broken is a
        # fault of its own, whatever else is wrong.
        cause = next((root[r] for r in comp.requires if r in root), None) \
            if st.state is State.MISSING else None
        if cause is None:
            root[comp.key] = item
            out.append(item)
        else:
            root[comp.key] = cause
            cause.then_also.append(item.title)
    return out


def prefix_section(name: str, path: Path, options: dict | None = None,
                   results: Sequence[tuple[Component, Status]] | None = None) -> Section:
    path = Path(path).expanduser()
    if not probe.is_prefix(path):
        return Section(name, [Item("prefix", "Prefix", BAD, "its folder is gone, or holds no Windows",
                                   "Nothing in it can start.",
                                   "If it was on a disk that is not connected, connect it. "
                                   "Otherwise restore a backup, or stop managing it.")])
    if results is None:
        results = survey(checks.components(), Context(prefix=path, options=dict(options or {})))
    inst = appimage.inspect(path)
    owned = inst is not None and inst.kind == appimage.LINKED
    return Section(name, fold(results, [_component_item(c, st, owned) for c, st in results]))


def last_start(path: Path, folder: Path | None = None) -> Section:
    """What the newest saved Start and check saw. It is a record, so a start
    after it (Affinity's Log.txt is newer) makes its problems a question."""
    path = Path(path).expanduser()
    found = startcheck.saved(path, folder or registry.manager_dir() / "startchecks")
    if not found:
        return Section(LAST_START, [Item(
            "never", "Start and check", UNSURE, "not done yet for this prefix", "",
            "It starts Affinity and reports what it really uses.")])
    saved, data = found[-1]
    when = str(data.get("started", "")).replace("T", " ")[:16]
    log = startcheck.log_path(path)
    try:
        # The check's own start writes the log too, and for as long as that
        # Affinity stays open: only a log begun well after it is another start.
        since = log is not None and log.stat().st_mtime > saved.stat().st_mtime + 60
    except OSError:
        since = False
    items = []
    for f in data.get("findings", []):
        if not isinstance(f, dict):
            continue
        level = {startcheck.OK: GOOD, startcheck.PROBLEM: BAD}.get(str(f.get("state")), UNSURE)
        text = str(f.get("detail", ""))
        remedy = ""
        if level == BAD:
            text += f" (seen {when})"
            remedy = "Start and check again after a repair."
            if since:
                level, remedy = UNSURE, "Affinity has run since: Start and check looks again."
        items.append(Item(f"start-{str(f.get('what', '')).lower()}", str(f.get("what", "")),
                          level, text, "", remedy))
    return Section(f"{LAST_START} ({when})", items) if items else Section(LAST_START, [])


def options_now() -> dict:
    """What the components compare against that needs no screen."""
    return {"affinity_latest": affinityupdate.latest(),
            "startchecks": registry.manager_dir() / "startchecks"}


def make(name: str = "", path: Path | None = None, options: dict | None = None) -> Checkup:
    sections = [computer()]
    if path is not None:
        sections += [prefix_section(name, path, options_now() if options is None else options),
                     last_start(path)]
    return Checkup(time.strftime("%Y-%m-%d %H:%M"), name if path is not None else "", sections)


# ── as text ──────────────────────────────────────────────────────────────────

def as_text(checkup: Checkup) -> str:
    """The checkup for a terminal, a file or an issue. Not redacted: the
    callers that share it do that (report.redact)."""
    out = [f"Checkup{': ' + checkup.prefix if checkup.prefix else ''}, {checkup.made}",
           checkup.verdict + "."]
    for level in (BAD, NOTE):
        for section in checkup.sections:
            for item in section.items:
                if item.level != level:
                    continue
                out += ["", f"{MARKS[level]} {item.title} ({section.title})", f"    {item.found}"]
                out += [f"    {line}" for line in (item.effect, item.remedy) if line]
                if item.command:
                    out.append(f"        {item.command}")
                elif item.fix:
                    out.append(f"    In the manager: {item.button}, on the {item.title} row.")
                if item.then_also:
                    out.append(f"    Then also: {', '.join(item.then_also)}.")
    for section in checkup.sections:
        rest = [i for i in section.items if i.level in (GOOD, UNSURE)]
        if rest:
            wide = max(len(i.title) for i in rest)
            out += ["", section.title]
            out += [f"  {MARKS[i.level]} {i.title:<{wide}}  {i.found}" for i in rest]
    return "\n".join(line.rstrip() for line in out) + "\n"


def _choose(reg: registry.Registry, wanted: str | None, every: bool) -> list[dict]:
    if every:
        return list(reg.entries)
    if wanted:
        entry = reg.by_name(wanted)
        if entry is None:
            known = ", ".join(e["name"] for e in reg.entries) or "none"
            raise SystemExit(f"No prefix is called {wanted!r}. The manager knows: {known}.")
        return [entry]
    entry = reg.by_name(defaultentry.current() or "")
    return [entry] if entry else reg.entries[:1]


def main(argv: list[str]) -> int:
    """The terminal command. 1 when something is wrong, so a script can ask."""
    from .report import redact
    parser = argparse.ArgumentParser(
        prog="checkup", description="Check this computer and a prefix. Changes nothing.")
    parser.add_argument("prefix", nargs="?", help="a prefix's name (the Default when left out)")
    parser.add_argument("--all", action="store_true", help="every prefix the manager knows")
    parser.add_argument("--json", action="store_true", help="for a program to read")
    args = parser.parse_args(argv)
    entries = _choose(registry.Registry(), args.prefix, args.all)
    made = [make(e["name"], Path(e["path"])) for e in entries] or [make()]
    if args.json:
        text = json.dumps([{**asdict(c), "verdict": c.verdict} for c in made], indent=1) + "\n"
    else:
        text = "\n".join(as_text(c) for c in made)
    sys.stdout.write(redact(text))
    return 1 if any(c.at(BAD) for c in made) else 0
