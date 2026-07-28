"""Validate the active funnel and diagnostic-question contracts."""

from __future__ import annotations

import csv
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

TEXT_TARGETS = [
    ROOT / "README.md",
    ROOT / "docs" / "PROJECT_HANDOFF.md",
    ROOT / "docs" / "phase4_event_dictionary_and_hypotheses.md",
    ROOT / "sql" / "04_event_dictionary_replay.sql",
    ROOT / "scripts" / "build_phase4_notebook.py",
    ROOT / "notebooks" / "04_event_dictionary_replay.ipynb",
    ROOT / "reports" / "phase4" / "event_type_dictionary.csv",
    ROOT / "reports" / "phase4" / "field_dictionary.csv",
    ROOT / "reports" / "phase4" / "metric_preregistration.csv",
    ROOT / "reports" / "phase4" / "diagnostic_question_preregistration.csv",
    ROOT / "reports" / "phase4" / "replay_summary.csv",
    ROOT / "docs" / "phase5_session_funnel_diagnostics.md",
    ROOT / "sql" / "05_session_funnel.sql",
    ROOT / "scripts" / "build_phase5_notebook.py",
    ROOT / "scripts" / "build_phase5_report_artifact.py",
    ROOT / "notebooks" / "05_session_funnel_diagnostics.ipynb",
    ROOT / "reports" / "phase5" / "funnel_metrics.csv",
    ROOT / "reports" / "phase5" / "evidence_summary.csv",
    ROOT / "reports" / "phase5" / "qa_checks.csv",
    ROOT / "reports" / "phase5" / "report_artifact.json",
    ROOT / "docs" / "phase9_business_driver_diagnostics.md",
    ROOT / "sql" / "09_business_driver_diagnostics.sql",
    ROOT / "scripts" / "build_phase9_notebook.py",
    ROOT / "scripts" / "phase9_advanced_analysis.py",
    ROOT / "scripts" / "build_phase9_report_artifact.py",
    ROOT / "scripts" / "check_phase9_results.py",
    ROOT / "notebooks" / "09_business_driver_diagnostics.ipynb",
    ROOT / "reports" / "phase9" / "analysis_contract.csv",
    ROOT / "reports" / "phase9" / "metric_definitions.csv",
    ROOT / "reports" / "phase9" / "evidence_summary.csv",
    ROOT / "reports" / "phase9" / "target_stability_by_block.csv",
    ROOT / "reports" / "phase9" / "adjusted_target_association.csv",
    ROOT / "reports" / "phase9" / "driver_multiple_comparisons.csv",
    ROOT / "reports" / "phase9" / "changepoint_sensitivity.csv",
    ROOT / "reports" / "phase9" / "experiment_cluster_adjustment.csv",
    ROOT / "reports" / "phase9" / "qa_checks.csv",
    ROOT / "reports" / "phase9" / "report_artifact.json",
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
    "Consistent if",
    "Inconsistent if",
    "Indeterminate",
    "SEG-H3-CATEGORY",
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

EXPECTED_LOSS_FORMULAS = {
    "M-LOSS-VTOC": "View sessions - VtoC sessions",
    "M-LOSS-CTOP": "VtoC sessions - VtoCtoP sessions",
}

EXPECTED_RETURN_METRIC = {
    "metric_id": "M-RETURN-D1-7",
    "metric_name": "Purchase-indexed D1-7 observable session return",
    "formula": (
        "eligible users with any later session on UTC calendar day 1-7 / "
        "users indexed on first-observed purchase date"
    ),
}

EXPECTED_DIAGNOSTICS = {
    "H1": "View-to-cart progression weakness",
    "H2": "Cart-to-purchase progression weakness",
}

EXPECTED_SEGMENTS = {
    "SEG-H1-CATEGORY": "H1",
    "SEG-H2-CATEGORY": "H2",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    errors: list[str] = []

    retired_registry = (
        ROOT / "reports" / "phase4"
        / "diagnostic_hypothesis_preregistration.csv"
    )
    if retired_registry.exists():
        errors.append(
            "retired diagnostic-hypothesis registry still exists: "
            f"{retired_registry.relative_to(ROOT)}"
        )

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
        actual_loss_formulas = {
            row["metric_id"]: row["formula"]
            for row in registry_rows
            if row["metric_id"] in EXPECTED_LOSS_FORMULAS
        }
        if actual_loss_formulas != EXPECTED_LOSS_FORMULAS:
            errors.append(
                "metric_preregistration loss formulas differ: "
                f"expected={EXPECTED_LOSS_FORMULAS} "
                f"actual={actual_loss_formulas}"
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

    diagnostic_path = (
        ROOT / "reports" / "phase4"
        / "diagnostic_question_preregistration.csv"
    )
    if diagnostic_path.exists():
        with diagnostic_path.open(encoding="utf-8", newline="") as handle:
            diagnostic_rows = list(csv.DictReader(handle))
        if diagnostic_rows:
            required_columns = {
                "diagnostic_id",
                "diagnostic_name",
                "diagnostic_question",
                "evidence_required",
                "evidence_strength_rule",
            }
            actual_columns = set(diagnostic_rows[0])
            missing_columns = required_columns - actual_columns
            if missing_columns:
                errors.append(
                    "diagnostic question registry is missing columns: "
                    f"{sorted(missing_columns)}"
                )
            retired_columns = {
                "mechanism_id",
                "mechanism_name",
                "support_rule",
                "refute_rule",
                "inconclusive_rule",
                "consistent_rule",
                "inconsistent_rule",
                "indeterminate_rule",
            } & actual_columns
            if retired_columns:
                errors.append(
                    "diagnostic question registry contains retired columns: "
                    f"{sorted(retired_columns)}"
                )
        actual_diagnostics = {
            row.get("diagnostic_id"): row.get("diagnostic_name")
            for row in diagnostic_rows
        }
        if actual_diagnostics != EXPECTED_DIAGNOSTICS:
            errors.append(
                "diagnostic question registry differs: "
                f"expected={EXPECTED_DIAGNOSTICS} actual={actual_diagnostics}"
            )
        for row in diagnostic_rows:
            evidence_rule = row.get("evidence_strength_rule", "")
            for label in ("Robust", "Directional", "Insufficient"):
                if label not in evidence_rule:
                    errors.append(
                        f"{row.get('diagnostic_id')} evidence rule is missing "
                        f"{label}"
                    )
            if "%" in evidence_rule:
                errors.append(
                    f"{row.get('diagnostic_id')} evidence rule contains a "
                    "retired fixed percentage threshold"
                )

    segment_path = ROOT / "reports" / "phase4" / "segment_preregistration.csv"
    if segment_path.exists():
        with segment_path.open(encoding="utf-8", newline="") as handle:
            segment_rows = list(csv.DictReader(handle))
        actual_segments = {
            row.get("segment_rule_id"): row.get("diagnostic_id")
            for row in segment_rows
        }
        if actual_segments != EXPECTED_SEGMENTS:
            errors.append(
                "segment diagnostic references differ: "
                f"expected={EXPECTED_SEGMENTS} actual={actual_segments}"
            )

    phase5_metric_path = ROOT / "reports" / "phase5" / "funnel_metrics.csv"
    if phase5_metric_path.exists():
        with phase5_metric_path.open(encoding="utf-8", newline="") as handle:
            phase5_metric_rows = list(csv.DictReader(handle))
        phase5_formulas = {
            row["metric_name"]: row["formula"]
            for row in phase5_metric_rows
        }
        if phase5_formulas != CANONICAL_FORMULAS:
            errors.append(
                "executed Phase 5 formulas differ: "
                f"expected={CANONICAL_FORMULAS} actual={phase5_formulas}"
            )
        for row in phase5_metric_rows:
            numerator = int(row["numerator"])
            denominator = int(row["denominator"])
            rate = float(row["rate"])
            if denominator <= 0 or numerator < 0 or numerator > denominator:
                errors.append(
                    f"{row['metric_id']} has invalid executed counts"
                )
            elif abs(rate - numerator / denominator) > 1e-12:
                errors.append(
                    f"{row['metric_id']} executed rate does not reconstruct"
                )

    phase5_qa_path = ROOT / "reports" / "phase5" / "qa_checks.csv"
    if phase5_qa_path.exists():
        with phase5_qa_path.open(encoding="utf-8", newline="") as handle:
            phase5_qa_rows = list(csv.DictReader(handle))
        failed_checks = [
            row["check_id"]
            for row in phase5_qa_rows
            if row["passed"].casefold() != "true"
        ]
        if failed_checks:
            errors.append(
                f"executed Phase 5 QA checks failed: {failed_checks}"
            )

    phase5_evidence_path = (
        ROOT / "reports" / "phase5" / "evidence_summary.csv"
    )
    if phase5_evidence_path.exists():
        with phase5_evidence_path.open(
            encoding="utf-8", newline=""
        ) as handle:
            phase5_evidence_rows = list(csv.DictReader(handle))
        if len(phase5_evidence_rows) != 1:
            errors.append(
                "executed Phase 5 evidence summary must contain exactly one row"
            )
        else:
            evidence = phase5_evidence_rows[0]
            if evidence["supported_diagnostic_id"] not in EXPECTED_DIAGNOSTICS:
                errors.append(
                    "executed Phase 5 evidence references an unknown diagnostic"
                )
            if evidence["evidence_strength"] not in {
                "Robust",
                "Directional",
                "Insufficient",
            }:
                errors.append(
                    "executed Phase 5 evidence strength is invalid: "
                    f"{evidence['evidence_strength']}"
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
        "absolute-loss metrics, H1/H2 diagnostic questions, segment references, "
        "and QA relationships are consistent."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
