"""The whole integration, run against Atrium's simulated house (`atrium_testkit`) — the check to run
before building a release: manifest, start-up with nothing installed, the card as owner, member and
guest, scan → identify → add, and commands to the strips it added."""

import pytest

atrium_testkit = pytest.importorskip("atrium_testkit")

from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_the_integration_works_in_a_simulated_house():
    report = atrium_testkit.check(ROOT, install=True)
    assert report.ok, report.text()
    assert not report.warnings, report.text()
