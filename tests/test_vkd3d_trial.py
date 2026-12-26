"""A newer vkd3d-proton out for testing (his word, 2026-12-26): offered on the
row, for one prefix, with the way back in the same menu; never installed by
itself."""
import copy
import json

import pytest
from test_setup_repair import env, piece_files, state  # noqa: F401 (env is a fixture)

from affinity_manager import maintenance, managerfiles
from affinity_manager.setup import catalog, checks
from affinity_manager.setup.engine import InstallError, State

NEW = {"x64/d3d12.dll": b"d3d12 3.2", "x64/d3d12core.dll": b"core 3.2"}


@pytest.fixture
def trial(env):  # noqa: F811
    """The env, with vkd3d-proton "2" out for testing beside the pinned "1"."""
    cat = env.ctx.options["catalog"]
    raw = piece_files(env, "vkd3d-new", "vkd3d-proton-3.2", NEW)
    env.ctx.options["catalog"] = catalog.replace(
        cat, trials={"vkd3d-proton": (catalog.Artifact(kind="vkd3d-proton", **raw),)})
    return env


def row(env):  # noqa: F811
    comp = next(c for c in checks.components() if c.key == "vkd3d-proton")
    st = comp.status(env.ctx)
    return comp, st, {c.payload: c for c in comp.choices(st)}


def change(env, ident):  # noqa: F811
    return checks.choose(env.ctx, "vkd3d-proton", "version", ident)


def test_no_choice_when_nothing_is_under_test(env):  # noqa: F811
    assert row(env)[2] == {}


def test_offered_but_not_installed_by_itself(trial):
    _, st, offered = row(trial)
    assert st.state is State.OK and "testing" not in st.detail
    assert offered["1"].checked and not offered["1"].enabled and "standard" in offered["1"].label
    assert offered["2"].enabled and "for testing" in offered["2"].label
    for name in ("d3d12.dll", "d3d12core.dll"):
        (trial.app / name).unlink()
    assert row(trial)[2] == {}                              # missing: Install, not a choice
    checks.fix(trial.ctx, ["vkd3d-proton"])
    assert row(trial)[1].values["current"] == "1"           # a new prefix gets the pinned one


def test_change_and_back(trial):
    assert "from Affinity's next start" in change(trial, "2")[0]
    _, st, offered = row(trial)
    assert st.state is State.OK and "for testing" in st.detail and offered["2"].checked
    assert (trial.app / "d3d12core.dll").read_bytes() == NEW["x64/d3d12core.dll"]
    change(trial, "1")
    assert row(trial)[1].values["current"] == "1"


def test_repair_keeps_the_version_under_test(trial):
    change(trial, "2")
    (trial.app / "d3d12.dll").write_bytes(b"wine's own")
    assert row(trial)[1].state is State.BROKEN
    checks.fix(trial.ctx, ["vkd3d-proton"])
    assert row(trial)[1].values["current"] == "2"


def test_a_manager_that_no_longer_offers_it_repairs_to_the_pinned_one(trial):
    change(trial, "2")
    trial.ctx.options["catalog"] = catalog.replace(trial.ctx.options["catalog"], trials={})
    assert row(trial)[1].state is State.BROKEN
    checks.fix(trial.ctx, ["vkd3d-proton"])
    assert state(trial, "vkd3d-proton") is State.OK


def test_an_unknown_version_is_refused(trial):
    with pytest.raises(InstallError):
        change(trial, "9")


def test_clean_and_manager_files_keep_it(trial, tmp_path):
    change(trial, "2")
    base, cat = tmp_path / "base", trial.ctx.options["catalog"]
    assert not any(i.kind == "store-piece" for i in maintenance.shared_cleanable([], cat, base))
    entry = next(e for e in managerfiles.inventory([], cat, base) if e.title == "vkd3d-proton 2")
    assert entry.kind is None and entry.status.startswith("For testing")
    # No longer offered: an older version like any other, and Clean may take it.
    cat = catalog.replace(cat, trials={})
    assert [i.path.name for i in maintenance.shared_cleanable([], cat, base) if i.kind == "store-piece"] == ["2"]


@pytest.fixture
def shipped():
    return json.loads(catalog.CATALOG.read_text())


def test_the_shipped_one(shipped):
    cat = catalog.parse(shipped)
    assert cat["vkd3d-proton"].id == "3.1"
    assert [a.id for a in cat.offered("vkd3d-proton")] == ["3.1", "3.2"]


@pytest.mark.parametrize("change_it", [
    lambda p: p["vkd3d-proton"]["testing"][0].update(id="3.1"),
    lambda p: p["vkd3d-proton"]["testing"][0]["files"].popitem(),
    lambda p: p["vkd3d-proton"]["testing"][0].update(files=p["vkd3d-proton"]["files"]),
    lambda p: p["loader"].update(testing=[copy.deepcopy(p["loader"])]),
    lambda p: p["launcher"].update(testing=[{}]),
])
def test_a_malformed_one_is_refused(shipped, change_it):
    change_it(shipped["pieces"])
    with pytest.raises(catalog.CatalogError):
        catalog.parse(shipped)
