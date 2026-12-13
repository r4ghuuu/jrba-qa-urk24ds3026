
import csv
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


REQUIREMENTS = {f"R{i}" for i in range(1, 14)}


def parse_junit(xml_file):
    """Read test results from a pytest JUnit XML report."""
    root = ET.parse(xml_file).getroot()

    totals = {
        "total": 0,
        "passed": 0,
        "failed": 0,
        "errors": 0,
        "skipped": 0,
    }

    suites = [root] if root.tag == "testsuite" else root.findall(".//testsuite")

    for suite in suites:
        for case in suite.findall("testcase"):
            totals["total"] += 1

            if case.find("failure") is not None:
                totals["failed"] += 1
            elif case.find("error") is not None:
                totals["errors"] += 1
            elif case.find("skipped") is not None:
                totals["skipped"] += 1
            else:
                totals["passed"] += 1

    return totals


def pass_rate(results):
    """Calculate pass percentage, excluding skipped tests."""
    executed = (
        results["passed"]
        + results["failed"]
        + results["errors"]
    )

    if executed == 0:
        return 0.0

    return round(results["passed"] / executed * 100, 1)


def load_bugs(csv_file):
    """Load bug records from a CSV file."""
    path = Path(csv_file)

    if not path.exists():
        return []

    with path.open("r", newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def bug_summary(bugs):
    """Count bugs by severity, priority, and status."""
    summary = {
        "severity": {},
        "priority": {},
        "status": {},
        "open_critical": 0,
        "open_major": 0,
    }

    for bug in bugs:
        severity = bug.get("severity", "").strip().capitalize()
        priority = bug.get("priority", "").strip().upper()
        status = bug.get("status", "").strip().lower()

        if severity:
            summary["severity"][severity] = (
                summary["severity"].get(severity, 0) + 1
            )

        if priority:
            summary["priority"][priority] = (
                summary["priority"].get(priority, 0) + 1
            )

        if status:
            summary["status"][status] = (
                summary["status"].get(status, 0) + 1
            )

        if status == "open" and severity == "Critical":
            summary["open_critical"] += 1

        if status == "open" and severity == "Major":
            summary["open_major"] += 1

    return summary


def requirement_coverage(csv_file):
    """Calculate coverage of requirements R1 to R13."""
    path = Path(csv_file)

    if not path.exists():
        return {
            "covered": set(),
            "missing": set(REQUIREMENTS),
            "percentage": 0.0,
        }

    covered = set()

    with path.open("r", newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)

        for row in reader:
            requirement = row.get("requirement", "").strip().upper()

            if requirement in REQUIREMENTS:
                covered.add(requirement)

            # Also support cells containing multiple requirement IDs.
            for item in requirement.replace(",", " ").split():
                if item in REQUIREMENTS:
                    covered.add(item)

    missing = REQUIREMENTS - covered
    percentage = round(len(covered) / len(REQUIREMENTS) * 100, 1)

    return {
        "covered": covered,
        "missing": missing,
        "percentage": percentage,
    }


def exit_decision(results, bugs, coverage):
    """Decide whether the application is ready for release."""
    summary = bug_summary(bugs)
    rate = pass_rate(results)

    go = (
        summary["open_critical"] == 0
        and summary["open_major"] <= 2
        and coverage["percentage"] == 100.0
        and rate >= 95.0
    )

    return "GO" if go else "NO-GO"


def main():
    if len(sys.argv) != 4:
        print(
            "Usage: python qa_metrics.py "
            "results.xml bugs.csv traceability.csv"
        )
        return 2

    xml_file, bugs_file, traceability_file = sys.argv[1:]

    if not Path(xml_file).exists():
        print(f"ERROR: Test results file not found: {xml_file}")
        return 2

    results = parse_junit(xml_file)
    bugs = load_bugs(bugs_file)
    summary = bug_summary(bugs)
    coverage = requirement_coverage(traceability_file)
    rate = pass_rate(results)
    decision = exit_decision(results, bugs, coverage)

    print("\n========== QA TEST METRICS ==========")
    print(f"Total tests       : {results['total']}")
    print(f"Passed            : {results['passed']}")
    print(f"Failed            : {results['failed']}")
    print(f"Errors            : {results['errors']}")
    print(f"Skipped           : {results['skipped']}")
    print(f"Pass rate         : {rate}%")

    print("\n========== BUG SUMMARY ==========")
    print(f"Total bugs        : {len(bugs)}")
    print(f"Open Critical     : {summary['open_critical']}")
    print(f"Open Major        : {summary['open_major']}")
    print(f"Severity counts   : {summary['severity']}")
    print(f"Priority counts   : {summary['priority']}")

    print("\n========== REQUIREMENT COVERAGE ==========")
    print(f"Covered           : {len(coverage['covered'])}/13")
    print(f"Coverage          : {coverage['percentage']}%")
    print(f"Missing           : {sorted(coverage['missing'])}")

    print("\n========== RELEASE DECISION ==========")
    print(f"Decision          : {decision}")

    if decision == "GO":
        print("All release criteria are satisfied.")
        return 0

    print("One or more release criteria are not satisfied.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
