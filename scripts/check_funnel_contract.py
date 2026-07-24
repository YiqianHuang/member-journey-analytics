"""Validate the active funnel and diagnostic-hypothesis contracts."""

from __future__ import annotations

import csv
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

TEXT_TARGETS = [
    ROOT / "README.md",
    ROOT / "docs" / "PROJECT_HANDOFF.md",
    ROOT / "docs" / "phase4_event_dictionary_and_hypotheses.md",
    ROOT / "docs" / "agent-memory" / "MEMORY.md",
    ROOT / "sql" / "04_event_dictionary_replay.sql",
    ROOT / "scripts" / "build_phase4_notebook.py",
    ROOT / "notebooks" / "04_event_dictionary_replay.ipynb",
    ROOT / "reports" / "phase4" / "event_type_dictionary.csv",
    ROOT / "reports" / "phase4" / "field_dictionary.csv",
    ROOT / "reports" / "phase4" / "metric_preregistration.csv",
    ROOT / "reports" / "phase4" / "diagnostic_hypothesis_preregistration.csv",
    ROOT / "reports" / "phase4" / "replay_summary.csv",
]

FORBIDDEN_ACTIVE_TEXT = [
    "V2C",
    "C2P",
    "V2C2P",
    "VtoC-qualified sessions",
    "VtoCtoP-qualified sessions",
    "VtoP-qualified sessions",
    "strict VtoC rate",
    "strict CtoP rate",
    "user-level funnel as secondary",
    "user-level secondary",
    "purchase-path bridge",
    "VtoP/path",
    "journey example",
    "journey replay",
    "M-PATH-NO-OBSERVED-CART",
    "M-RETURN-D7",
    "Purchase-indexed D7 observable return",
    "D7 session return",
    "M1-dominant",
    "M2-dominant",
    "high-intent sessions",
    "dominant mechanism",
]

CANONICAL_FORMULAS = {
    "VtoC rate": "VtoC sessions / View sessions",
    "CtoP rate": "VtoCtoP sessions / VtoC sessions",
    "VtoCtoP rate": "VtoCtoP sessions / View sessions",
    "VtoP rate": "VtoP sessions / View sessions",
}

EXPECTED_FUNNEL_IDS = {
    "M-FUNNEL-VTOC",
    "M-FUNNEL-CTOP",
    "M-FUNNEL-VTOCTOP",
    "M-FUNNEL-VTOP",
}

EXPECTED_RETURN_METRIC = {
    "metric_id": "M-RETURN-D1-7",
    "metric_name": "Purchase-indexed D1-7 observable session return",
    "formula": (
        "eligible users with any later session on UTC calendar day 1-7 / "
        "users indexed on first-observed purchase date"
    ),
}

EXPECTED_HYPOTHESES = {
    "H1": "View-to-cart progression weakness",
    "H2": "Cart-to-purchase progression weakness",
    "H3": "Post-purchase D1-7 observable return weakness",
}

EXPECTED_HYPOTHESIS_RULES = {
    "H1": {
        "consistent_rule": (
            "Consistent if full-month VtoC rate <20%, at least 4 of 5 "
            "cart-intensity regimes are <20%, and first-view segments covering "
            "at least 75% of eligible sessions are <25%."
        ),
        "inconsistent_rule": (
            "Inconsistent if full-month VtoC rate >=30%, at least 4 of 5 "
            "regimes are >=25%, and first-view segments covering at least 75% "
            "of eligible sessions are >=25%."
        ),
        "indeterminate_rule": (
            "Indeterminate otherwise, or if regime/segment direction reverses "
            "materially or unknown-category coverage prevents the 75% check."
        ),
    },
    "H2": {
        "consistent_rule": (
            "Consistent if full-month CtoP rate <40%, at least 4 of 5 regimes "
            "are <50%, and D1-7 later-session purchase recovery among fully "
            "observable cart abandoners is <25%."
        ),
        "inconsistent_rule": (
            "Inconsistent if full-month CtoP rate >=60% and at least 4 of 5 "
            "regimes are >=50%, or recovery-adjusted completion is >=75%."
        ),
        "indeterminate_rule": (
            "Indeterminate if CtoP rate is 40-60%, regimes disagree, or "
            "later-session recovery cannot be measured with complete follow-up."
        ),
    },
    "H3": {
        "consistent_rule": (
            "Consistent if purchase-indexed D1-7 observable session return "
            "<15% overall and segments covering at least 75% of eligible users "
            "are each <20%."
        ),
        "inconsistent_rule": (
            "Inconsistent if D1-7 observable session return >=30% overall and "
            "segments covering at least 75% of eligible users are each >=25%."
        ),
        "indeterminate_rule": (
            "Indeterminate if overall D1-7 return is 15-30%, segment results "
            "diverge, cells are too small, or complete follow-up coverage is "
            "insufficient."
        ),
    },
}

EXPECTED_SEGMENTS = {
    "SEG-H1-CATEGORY": "H1",
    "SEG-H3-CATEGORY": "H3",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    errors: list[str] = []

    for path in TEXT_TARGETS:
        if not path.exists():
            errors.append(f"missing required artifact: {path.relative_to(ROOT)}")
            continue
        text = read_text(path)
        for forbidden in FORBIDDEN_ACTIVE_TEXT:
            if forbidden.casefold() in text.casefold():
                errors.append(
                    f"{path.relative_to(ROOT)} contains retired text: {forbidden}"
                )

    contract_targets = [
        ROOT / "README.md",
        ROOT / "docs" / "PROJECT_HANDOFF.md",
        ROOT / "docs" / "phase4_event_dictionary_and_hypotheses.md",
    ]
    for path in contract_targets:
        text = read_text(path)
        for metric_name, formula in CANONICAL_FORMULAS.items():
            if formula not in text:
                errors.append(
                    f"{path.relative_to(ROOT)} is missing {metric_name}: {formula}"
                )

    registry_path = ROOT / "reports" / "phase4" / "metric_preregistration.csv"
    if registry_path.exists():
        with registry_path.open(encoding="utf-8", newline="") as handle:
            registry_rows = list(csv.DictReader(handle))
        actual_ids = {
            row["metric_id"]
            for row in registry_rows
            if row["metric_id"].startswith("M-FUNNEL-")
        }
        if actual_ids != EXPECTED_FUNNEL_IDS:
            errors.append(
                "metric_preregistration funnel IDs differ: "
                f"expected={sorted(EXPECTED_FUNNEL_IDS)} actual={sorted(actual_ids)}"
            )
        actual_formulas = {
            row["metric_name"]: row["formula"]
            for row in registry_rows
            if row["metric_id"] in EXPECTED_FUNNEL_IDS
        }
        if actual_formulas != CANONICAL_FORMULAS:
            errors.append(
                "metric_preregistration formulas differ: "
                f"expected={CANONICAL_FORMULAS} actual={actual_formulas}"
            )
        return_rows = [
            row for row in registry_rows
            if row["metric_id"] == EXPECTED_RETURN_METRIC["metric_id"]
        ]
        if len(return_rows) != 1:
            errors.append(
                "metric_preregistration must contain exactly one "
                f"{EXPECTED_RETURN_METRIC['metric_id']} row"
            )
        else:
            actual_return = {
                key: return_rows[0][key] for key in EXPECTED_RETURN_METRIC
            }
            if actual_return != EXPECTED_RETURN_METRIC:
                errors.append(
                    "return metric contract differs: "
                    f"expected={EXPECTED_RETURN_METRIC} actual={actual_return}"
                )

    hypothesis_path = (
        ROOT / "reports" / "phase4"
        / "diagnostic_hypothesis_preregistration.csv"
    )
    if hypothesis_path.exists():
        with hypothesis_path.open(encoding="utf-8", newline="") as handle:
            hypothesis_rows = list(csv.DictReader(handle))
        if hypothesis_rows:
            required_columns = {
                "hypothesis_id",
                "hypothesis_name",
                "consistent_rule",
                "inconsistent_rule",
                "indeterminate_rule",
            }
            actual_columns = set(hypothesis_rows[0])
            missing_columns = required_columns - actual_columns
            if missing_columns:
                errors.append(
                    "diagnostic hypothesis registry is missing columns: "
                    f"{sorted(missing_columns)}"
                )
            retired_columns = {
                "mechanism_id",
                "mechanism_name",
                "support_rule",
                "refute_rule",
                "inconclusive_rule",
            } & actual_columns
            if retired_columns:
                errors.append(
                    "diagnostic hypothesis registry contains retired columns: "
                    f"{sorted(retired_columns)}"
                )
        actual_hypotheses = {
            row.get("hypothesis_id"): row.get("hypothesis_name")
            for row in hypothesis_rows
        }
        if actual_hypotheses != EXPECTED_HYPOTHESES:
            errors.append(
                "diagnostic hypothesis registry differs: "
                f"expected={EXPECTED_HYPOTHESES} actual={actual_hypotheses}"
            )
        actual_rules = {
            row.get("hypothesis_id"): {
                rule_name: row.get(rule_name)
                for rule_name in (
                    "consistent_rule",
                    "inconsistent_rule",
                    "indeterminate_rule",
                )
            }
            for row in hypothesis_rows
        }
        if actual_rules != EXPECTED_HYPOTHESIS_RULES:
            errors.append(
                "diagnostic hypothesis numerical bands differ from the locked "
                "contract"
            )

    segment_path = ROOT / "reports" / "phase4" / "segment_preregistration.csv"
    if segment_path.exists():
        with segment_path.open(encoding="utf-8", newline="") as handle:
            segment_rows = list(csv.DictReader(handle))
        actual_segments = {
            row.get("segment_rule_id"): row.get("hypothesis_id")
            for row in segment_rows
        }
        if actual_segments != EXPECTED_SEGMENTS:
            errors.append(
                "segment hypothesis references differ: "
                f"expected={EXPECTED_SEGMENTS} actual={actual_segments}"
            )

    handoff = read_text(ROOT / "docs" / "PROJECT_HANDOFF.md")
    required_relationships = [
        "View sessions ≥ VtoC sessions",
        "VtoC sessions ≥ VtoCtoP sessions",
        "View sessions ≥ VtoP sessions",
        "VtoP sessions ≥ VtoCtoP sessions",
    ]
    for relationship in required_relationships:
        if relationship not in handoff:
            errors.append(f"PROJECT_HANDOFF.md is missing QA rule: {relationship}")

    if errors:
        print("Analysis contract validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        "Analysis contract validation passed: funnel formulas, return metric, "
        "diagnostic hypotheses, segment references, and QA relationships are "
        "consistent."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
