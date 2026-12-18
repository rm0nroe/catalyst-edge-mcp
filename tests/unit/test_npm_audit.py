import copy
import json
import subprocess
from pathlib import Path

import pytest

from scripts.audit_npm import SEVERITIES, check_audit, main

ROOT = Path(__file__).parents[2]


def clean_report():
    return {
        "auditReportVersion": 2,
        "metadata": {"vulnerabilities": dict.fromkeys(SEVERITIES, 0)},
        "vulnerabilities": {},
    }


@pytest.mark.parametrize("severity", ["info", "low", "moderate", "high", "critical"])
@pytest.mark.parametrize("name", ["node-forge", "undici", "cross-spawn", "zod", "unknown"])
def test_npm_audit_has_no_exceptions(name, severity):
    report = clean_report()
    report["vulnerabilities"][name] = {"severity": severity}
    report["metadata"]["vulnerabilities"][severity] = 1
    report["metadata"]["vulnerabilities"]["total"] = 1
    with pytest.raises(ValueError, match="no exceptions"):
        check_audit(report)


def test_npm_audit_rejects_even_the_former_exception():
    report = clean_report()
    report["vulnerabilities"] = {
        "node-forge": {
            "via": [{"url": "https://github.com/advisories/GHSA-86w9-cpqp-85rv"}],
            "fixAvailable": False,
        },
        "@anthropic-ai/mcpb": {"via": ["node-forge"], "fixAvailable": False},
    }
    report["metadata"]["vulnerabilities"].update(low=2, total=2)
    with pytest.raises(ValueError, match="no exceptions"):
        check_audit(report)


def test_npm_audit_requires_consistent_zero_counts():
    report = clean_report()
    check_audit(report)
    for field, value in (("low", 1), ("total", 1), ("info", -1), ("high", False)):
        changed = copy.deepcopy(report)
        changed["metadata"]["vulnerabilities"][field] = value
        with pytest.raises(ValueError, match="inconsistent"):
            check_audit(changed)


@pytest.mark.parametrize(
    ("status", "output"),
    [
        (1, json.dumps(clean_report())),
        (2, json.dumps(clean_report())),
        (0, "not json"),
        (0, '{"error":"registry unavailable"}'),
        (0, '{"auditReportVersion":99}'),
        (0, '{"auditReportVersion":2,"vulnerabilities":{}}'),
        (0, "[]"),
    ],
)
def test_npm_audit_command_fails_closed(monkeypatch, status, output):
    def audit(command, **kwargs):
        assert command == ["npm", "audit", "--json", "--audit-level=low"]
        return subprocess.CompletedProcess(command, status, stdout=output, stderr="")

    monkeypatch.setattr(subprocess, "run", audit)
    with pytest.raises(SystemExit, match="npm audit gate failed"):
        main()


def test_npm_audit_command_accepts_only_clean_exit_and_report(monkeypatch):
    def audit(command, **kwargs):
        assert command == ["npm", "audit", "--json", "--audit-level=low"]
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps(clean_report()), stderr="")

    monkeypatch.setattr(subprocess, "run", audit)
    main()


def test_npm_audit_command_rejects_missing_executable(monkeypatch):
    def audit(*args, **kwargs):
        raise FileNotFoundError("npm missing")

    monkeypatch.setattr(subprocess, "run", audit)
    with pytest.raises(SystemExit, match="npm missing"):
        main()


def test_remediated_lock_has_no_stale_nested_copies():
    package = json.loads((ROOT / "package.json").read_text())
    lock = json.loads((ROOT / "package-lock.json").read_text())
    expected = {
        "node-forge": "1.4.5",
        "undici": "6.29.2",
        "cross-spawn": "7.1.2",
        "zod": "4.6.7",
        "@vercel/oidc": "4.0.6",
        "@vercel/cli-config": "0.3.6",
    }
    for name, version in expected.items():
        matches = [
            entry
            for path, entry in lock["packages"].items()
            if path.endswith(f"node_modules/{name}")
        ]
        assert matches, name
        assert all(entry["version"] == version for entry in matches), name
        assert all(entry["integrity"].startswith("sha512-") for entry in matches), name
    for name in ("node-forge", "undici", "cross-spawn", "zod"):
        assert package["overrides"][name] == expected[name]
    assert package["overrides"]["@vercel/blob"]["@vercel/oidc"] == expected["@vercel/oidc"]
    assert package["overrides"]["tmp"] == "0.2.7"
