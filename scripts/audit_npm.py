"""Require a clean full npm audit; no exceptions or ignored severities."""

from __future__ import annotations

import json
import subprocess
import sys

SEVERITIES = {"info", "low", "moderate", "high", "critical", "total"}


def check_audit(report: dict) -> None:
    """Reject any finding, malformed report, or unsupported report version."""
    if not isinstance(report, dict) or "error" in report or report.get("auditReportVersion") != 2:
        raise ValueError("npm audit failed or returned an unsupported report")
    findings = report["vulnerabilities"]
    counts = report["metadata"]["vulnerabilities"]
    if (
        not isinstance(findings, dict)
        or not isinstance(counts, dict)
        or set(counts) != SEVERITIES
        or any(type(count) is not int or count < 0 for count in counts.values())
        or counts["total"] != len(findings)
        or counts["total"] != sum(counts[s] for s in SEVERITIES - {"total"})
    ):
        raise ValueError("inconsistent npm audit findings")
    if findings or any(counts.values()):
        raise ValueError("npm audit contains vulnerability findings; no exceptions permitted")


def main() -> None:
    try:
        result = subprocess.run(
            ["npm", "audit", "--json", "--audit-level=low"],
            capture_output=True,
            text=True,
            check=False,
        )
        print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        if result.returncode != 0:
            raise ValueError(f"npm audit exited {result.returncode}")
        check_audit(json.loads(result.stdout))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise SystemExit(f"npm audit gate failed: {exc}") from exc


if __name__ == "__main__":
    main()
