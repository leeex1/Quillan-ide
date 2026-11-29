#!/usr/bin/env python3
"""Run the deterministic quillancode unit suite for CI.

These five cases are intentionally excluded: each one asserts against the
developer host (an installed opencode CLI, local agent/command definitions, a
usable free-tier account, a built Electron runtime, or a live upgrade
check). They are covered by local verification and by the parity harness;
CI must remain reproducible on a clean GitHub runner.
"""

from __future__ import annotations

import unittest
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"

# Unit tests import sibling modules by bare name; make the tests directory
# importable on clean GitHub runners (there is no tests/__init__.py).
import sys  # noqa: E402

sys.path.insert(0, str(TESTS))

HOST_DEPENDENT = (
    "test_core.EcosystemTests.test_agent_and_skill_discovery",
    "test_core.ParityTests.test_custom_command_loading_and_substitution",
    "test_core.FreeTierTests.test_free_tier_discovery_plug_and_install",
    "test_core.DesktopIdeTests.test_electron_shell_sources",
    "test_core.LifecycleTests.test_debug_upgrade_uninstall_runtime_behavior",
)


def _iter_tests(suite: unittest.TestSuite) -> Iterable[unittest.TestCase]:
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item  # type: ignore[misc]


def build_suite() -> unittest.TestSuite:
    loaded = unittest.defaultTestLoader.discover(str(TESTS))
    selected = unittest.TestSuite()
    skipped: list[str] = []
    for test in _iter_tests(loaded):
        test_id = test.id()  # type: ignore[attr-defined]
        if any(test_id.endswith(name) for name in HOST_DEPENDENT):
            skipped.append(test_id)
            continue
        selected.addTest(test)
    print(f"CI_SKIP_HOST_DEPENDENT={len(skipped)}")
    for test_id in skipped:
        print(f"  skip {test_id}")
    return selected


def main() -> int:
    result = unittest.TextTestRunner(verbosity=1).run(build_suite())
    print(f"CI_TESTS_RUN={result.testsRun} CI_TESTS_OK={result.wasSuccessful()}")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
