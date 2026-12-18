# Probe plugin (not for upstream): record every "unclosed database" ResourceWarning,
# the test it surfaced in, and where the sqlite3 connection was allocated.
import gc
import json
import os
import tracemalloc
import warnings

import pytest

RESULTS = []


def _alloc(source):
    tb = tracemalloc.get_object_traceback(source) if source is not None else None
    return [f"{f.filename}:{f.lineno}" for f in tb] if tb else []


def _record(kind, nodeid, wm):
    if issubclass(wm.category, ResourceWarning) and "unclosed database" in str(wm.message):
        RESULTS.append({"kind": kind, "test": nodeid, "alloc": _alloc(getattr(wm, "source", None))})


def pytest_warning_recorded(warning_message, when, nodeid, location):
    _record("seen-" + when, nodeid, warning_message)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_teardown(item, nextitem):
    yield
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ResourceWarning)
        gc.collect()
    for wm in caught:
        _record("gc-after", item.nodeid, wm)


def pytest_sessionfinish(session):
    wid = os.environ.get("PYTEST_XDIST_WORKER", "main")
    with open(f"leaks-{wid}.jsonl", "w") as f:
        for r in RESULTS:
            f.write(json.dumps(r) + "\n")
