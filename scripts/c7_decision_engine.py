"""DroneGuard C7 decision engine — consolidated draft.

Consumes normalized observations; it does not parse raw flight logs, verify
Ed25519 signatures, authenticate Home, or establish independent capture time.
The B0-B3 matrix and aggregation identifier are draft configuration pending
team approval.
"""

import json
from datetime import time, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from jsonschema import Draft202012Validator, RefResolver


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = PROJECT_ROOT / "interfaces" / "v0.3" / "schemas"

ENGINE_VERSION = "0.2.0"
AGGREGATION_ID = "ANY_VIOLATION_ALL_COMPLIANT_V1"

RULE_IDS = (
    "altitude",
    "geofence",
    "operating_time",
)

# Proposed ablation matrix. Confirm with the team before treating as frozen.
VARIANT_REQUIRED_STATES = {
    "rule_only": (),
    "integrity_only": ("integrity",),
    "cross_log_only": ("source_consistency",),
    "full": (
        "integrity",
        "collection_time",
        "temporal_coverage",
        "measurement_quality",
        "source_consistency",
    ),
}

# Measurement associated with each mission rule.
RULE_MEASUREMENTS = {
    "altitude": "altitude",
    "geofence": "position",
    "operating_time": "time",
}


class C7ValidationError(ValueError):
    """Invalid C7 input or evaluation request."""


def load_json(path):
    path = Path(path)

    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)

    except (OSError, json.JSONDecodeError) as exc:
        raise C7ValidationError(
            f"Cannot load JSON {path}: {exc}"
        ) from exc


def validate_document(document, schema_name):
    schema_path = SCHEMA_DIR / schema_name
    common_path = SCHEMA_DIR / "common.schema.json"

    if not schema_path.is_file():
        raise C7ValidationError(
            f"Schema not found: {schema_path}"
        )

    schema = load_json(schema_path)
    common = load_json(common_path)

    resolver = RefResolver(
        base_uri=schema_path.resolve().as_uri(),
        referrer=schema,
        store={
            common["$id"]: common,
            common_path.resolve().as_uri(): common,
        },
    )

    errors = sorted(
        Draft202012Validator(
            schema,
            resolver=resolver,
        ).iter_errors(document),
        key=lambda error: list(error.absolute_path),
    )

    if errors:
        detail = "\n".join(
            f"{list(error.absolute_path)}: {error.message}"
            for error in errors
        )

        raise C7ValidationError(
            "Schema validation failed:\n" + detail
        )

    return True


def validate_input_identity(mission_rules, bundle, trust_state):
    docs = {
        "mission_rules": mission_rules,
        "bundle": bundle,
        "trust_state": trust_state,
    }

    for name, doc in docs.items():
        if not isinstance(doc, dict):
            raise C7ValidationError(
                f"{name} must be a JSON object"
            )

        if not doc.get("mission_id"):
            raise C7ValidationError(
                f"{name} is missing mission_id"
            )

        if name != "mission_rules" and not doc.get("run_id"):
            raise C7ValidationError(
                f"{name} is missing run_id"
            )

    if len({doc["mission_id"] for doc in docs.values()}) != 1:
        raise C7ValidationError(
            "Mission ID mismatch across C7 inputs"
        )

    run_id = bundle["run_id"]

    if trust_state["run_id"] != run_id:
        raise C7ValidationError(
            "Run ID mismatch between bundle and trust state"
        )

    if run_id not in mission_rules.get("planned_run_ids", []):
        raise C7ValidationError(
            "Run ID is not authorized by mission policy"
        )

    return True


def get_trust_state(
    document,
    state_name,
    source_id=None,
    source_pair=None,
    required_measurement=None,
):
    if source_id is not None and source_pair is not None:
        raise C7ValidationError(
            "Specify source_id or source_pair, not both"
        )

    matches = []

    for state in document.get("states", []):
        if state.get("state") != state_name:
            continue

        if source_pair is not None:
            pair = state.get("source_pair")

            if pair is None or set(pair) != set(source_pair):
                continue

        elif source_id is not None:
            if state.get("source_id") != source_id:
                continue

        if required_measurement is not None:
            scope = state.get("scope")

            if (
                not isinstance(scope, dict)
                or scope.get("measurement") != required_measurement
            ):
                continue

        matches.append(state)

    if len(matches) > 1:
        raise C7ValidationError(
            f"Multiple trust states found for {state_name}"
        )

    return matches[0] if matches else None


def is_trust_state_eligible(state):
    """Return True only when a trust state is satisfied and properly scoped."""
    if not isinstance(state, dict):
        return False

    if state.get("status") != "satisfied":
        return False

    scope = state.get("scope")

    valid_scope_kinds = {
        "whole_file",
        "whole_run",
        "utc_interval",
        "record_range",
        "aligned_overlap",
    }

    return (
        isinstance(scope, dict)
        and scope.get("kind") in valid_scope_kinds
        and bool(state.get("evidence_refs"))
    )


def trust_scope_matches(
    state,
    required_kind=None,
    required_measurement=None,
):
    if not is_trust_state_eligible(state):
        return False

    scope = state["scope"]

    if (
        required_kind is not None
        and scope.get("kind") != required_kind
    ):
        return False

    if (
        required_measurement is not None
        and scope.get("measurement") != required_measurement
    ):
        return False

    return True


def _reason(code, text):
    return {
        "code": code,
        "text": text,
    }


def _evaluate_altitude(policy, obs):
    rule = policy["rules"]["altitude"]
    value = obs.get("max_altitude_m")

    if not isinstance(value, (int, float)):
        return "inconclusive", [
            _reason(
                "ALTITUDE_MISSING",
                "Maximum altitude is missing.",
            )
        ]

    if rule["altitude_reference"] != "relative_home":
        return "inconclusive", [
            _reason(
                "ALTITUDE_REFERENCE_UNSUPPORTED",
                "AMSL conversion is not implemented; relative_home is required.",
            )
        ]

    if value > rule["max_altitude_m"]:
        return "violation", [
            _reason(
                "ALTITUDE_LIMIT_EXCEEDED",
                f"Observed {value} m exceeds "
                f"{rule['max_altitude_m']} m.",
            )
        ]

    if obs.get("coverage_complete") is not True:
        return "inconclusive", [
            _reason(
                "ALTITUDE_COVERAGE_INCOMPLETE",
                "No breach observed, but complete coverage is not established.",
            )
        ]

    return "compliant", [
        _reason(
            "ALTITUDE_WITHIN_LIMIT",
            "Altitude is within the approved limit.",
        )
    ]


def _evaluate_geofence(policy, obs):
    rule = policy["rules"]["geofence"]
    value = obs.get("max_distance_from_center_m")

    if not isinstance(value, (int, float)):
        return "inconclusive", [
            _reason(
                "GEOFENCE_MISSING",
                "Maximum fence distance is missing.",
            )
        ]

    if rule["center"] == "home":
        return "inconclusive", [
            _reason(
                "HOME_NOT_AUTHENTICATED",
                "Home-based fence cannot be evaluated until Home is authenticated.",
            )
        ]

    limit = rule["radius_m"]

    if value > limit:
        return "violation", [
            _reason(
                "GEOFENCE_LIMIT_EXCEEDED",
                f"Observed {value} m exceeds approved radius {limit} m.",
            )
        ]

    if obs.get("coverage_complete") is not True:
        return "inconclusive", [
            _reason(
                "GEOFENCE_COVERAGE_INCOMPLETE",
                "No breach observed, but complete coverage is not established.",
            )
        ]

    return "compliant", [
        _reason(
            "GEOFENCE_WITHIN_LIMIT",
            "Position is within the approved radius.",
        )
    ]


def _parse_utc(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("UTC timestamp must end in Z")

    return datetime.fromisoformat(
        value[:-1] + "+00:00"
    )


def _evaluate_operating_time(policy, obs):
    rule = policy["rules"]["operating_time"]

    if (
        not obs.get("armed_start_utc")
        or not obs.get("armed_end_utc")
    ):
        return "inconclusive", [
            _reason(
                "ARMED_INTERVAL_MISSING",
                "Armed start and end timestamps are required.",
            )
        ]

    try:
        start = _parse_utc(
            obs["armed_start_utc"]
        ).astimezone(
            ZoneInfo(rule["timezone"])
        )

        end = _parse_utc(
            obs["armed_end_utc"]
        ).astimezone(
            ZoneInfo(rule["timezone"])
        )

        window_start = time.fromisoformat(
            rule["window_start_local"]
        )

        window_end = time.fromisoformat(
            rule["window_end_local"]
        )

    except (ValueError, KeyError):
        return "inconclusive", [
            _reason(
                "TIME_INVALID",
                "Timestamp or timezone is invalid.",
            )
        ]

    if end < start:
        return "inconclusive", [
            _reason(
                "ARMED_INTERVAL_INVALID",
                "Armed end precedes start.",
            )
        ]

    start_time = start.timetz().replace(tzinfo=None)

    if window_start < window_end:
        window_start_dt = datetime.combine(
            start.date(), window_start, tzinfo=start.tzinfo
        )
        window_end_dt = datetime.combine(
            start.date(), window_end, tzinfo=start.tzinfo
        )

        inside = (
            start >= window_start_dt
            and end < window_end_dt
        )

    else:
        # Overnight window, for example 22:00 to 02:00.
        if start_time >= window_start:
            window_date = start.date()
        elif start_time < window_end:
            window_date = start.date() - timedelta(days=1)
        else:
            window_date = None

        if window_date is None:
            inside = False
        else:
            window_start_dt = datetime.combine(
                window_date, window_start, tzinfo=start.tzinfo
            )
            window_end_dt = datetime.combine(
                window_date + timedelta(days=1),
                window_end,
                tzinfo=start.tzinfo,
            )

            inside = (
                start >= window_start_dt
                and end < window_end_dt
            )

    if not inside:
        return "violation", [
            _reason(
                "OPERATING_TIME_WINDOW_EXCEEDED",
                "Armed period is not wholly within the approved window.",
            )
        ]

    if obs.get("independent_time_verified") is not True:
        return "inconclusive", [
            _reason(
                "INDEPENDENT_TIME_UNVERIFIED",
                "Independent time verification is required.",
            )
        ]

    return "compliant", [
        _reason(
            "OPERATING_TIME_WITHIN_WINDOW",
            "Independently verified armed period is within the window.",
        )
    ]


def _check_required_states(
    trust_doc,
    source_ids,
    required,
    required_measurement=None,
):
    missing = []

    for name in required:

        if name == "source_consistency":
            if len(source_ids) < 2:
                missing.append(name)
                continue

            for i, first in enumerate(source_ids):
                for second in source_ids[i + 1:]:

                    state = get_trust_state(
                        trust_doc,
                        name,
                        source_pair=[first, second],
                        required_measurement=required_measurement,
                    )

                    if not trust_scope_matches(
                        state,
                        required_measurement=required_measurement,
                    ):
                        missing.append(name)

        else:
            for source_id in source_ids:
                state = get_trust_state(
                    trust_doc,
                    name,
                    source_id=source_id,
                )

                if not is_trust_state_eligible(state):
                    missing.append(name)

    return not missing


def evaluate_rule(
    rule_id,
    mission_rules,
    observations,
    eligible_sources,
    evidence_refs,
    required_states=(),
    trust_document=None,
):
    if rule_id not in RULE_IDS:
        raise C7ValidationError(
            f"Unsupported rule_id: {rule_id}"
        )

    sources = list(eligible_sources)
    refs = list(evidence_refs)
    required = list(required_states)

    required_records = [
        {
            "state": name,
            "status": "satisfied",
        }
        for name in required
    ]

    required_measurement = RULE_MEASUREMENTS[rule_id]

    if required and (
        trust_document is None
        or not _check_required_states(
            trust_document,
            sources,
            required,
            required_measurement,
        )
    ):
        return {
            "rule_id": rule_id,
            "outcome": "inconclusive",
            "required_states": [
                {
                    "state": name,
                    "status": "unknown",
                }
                for name in required
            ],
            "eligible_sources": [],
            "reasons": [
                _reason(
                    "REQUIRED_TRUST_NOT_SATISFIED",
                    "A required trust state is missing or ineligible.",
                )
            ],
        }

    if not sources or not refs:
        return {
            "rule_id": rule_id,
            "outcome": "inconclusive",
            "required_states": required_records,
            "eligible_sources": [],
            "reasons": [
                _reason(
                    "NO_ELIGIBLE_EVIDENCE",
                    "Eligible sources and evidence references are required.",
                )
            ],
        }

    evaluator = {
        "altitude": _evaluate_altitude,
        "geofence": _evaluate_geofence,
        "operating_time": _evaluate_operating_time,
    }[rule_id]

    outcome, reasons = evaluator(
        mission_rules,
        observations,
    )

    result = {
        "rule_id": rule_id,
        "outcome": outcome,
        "required_states": required_records,
        "eligible_sources": sources,
        "reasons": reasons,
    }

    if outcome in ("compliant", "violation"):
        result["evidence_refs"] = refs

    allowed = (
        "max_altitude_m",
        "max_distance_from_center_m",
        "armed_start_utc",
        "armed_end_utc",
        "first_breach_utc",
    )

    observed = {
        key: observations[key]
        for key in allowed
        if key in observations
    }

    if observed:
        result["observed"] = observed

    return result


def aggregate_mission(rule_results):
    if not rule_results:
        raise C7ValidationError(
            "At least one rule result is required"
        )

    outcomes = [
        item.get("outcome")
        for item in rule_results
    ]

    if any(
        value not in (
            "compliant",
            "violation",
            "inconclusive",
        )
        for value in outcomes
    ):
        raise C7ValidationError(
            "Invalid rule outcome"
        )

    if "violation" in outcomes:
        outcome = "violation"
        code = "MISSION_HAS_VIOLATION"
        message = "At least one rule is a violation."

    elif all(value == "compliant" for value in outcomes):
        outcome = "compliant"
        code = "ALL_RULES_COMPLIANT"
        message = "All evaluated rules are compliant."

    else:
        outcome = "inconclusive"
        code = "MISSION_INCONCLUSIVE"
        message = "At least one rule is inconclusive."

    return {
        "outcome": outcome,
        "aggregation": AGGREGATION_ID,
        "reasons": [
            _reason(code, message)
        ],
    }


def evaluate_mission(
    mission_rules,
    bundle,
    trust_document,
    observations_by_rule,
    evidence_by_rule,
    variant="full",
    required_states_by_rule=None,
):
    """Evaluate all required mission rules and aggregate the mission result."""

    validate_input_identity(
        mission_rules,
        bundle,
        trust_document,
    )

    if variant not in VARIANT_REQUIRED_STATES:
        raise C7ValidationError(
            f"Unsupported evaluation variant: {variant}"
        )

    if required_states_by_rule is not None:
        if not isinstance(required_states_by_rule, dict):
            raise C7ValidationError(
                "required_states_by_rule must be a dictionary"
            )

    rule_results = []

    for rule_id in RULE_IDS:
        observations = observations_by_rule.get(
            rule_id,
            {},
        )

        evidence = evidence_by_rule.get(
            rule_id,
            {},
        )

        eligible_sources = evidence.get(
            "source_ids",
            [],
        )

        evidence_refs = evidence.get(
            "evidence_refs",
            [],
        )

        if required_states_by_rule is not None:
            required_states = required_states_by_rule.get(
                rule_id,
                VARIANT_REQUIRED_STATES[variant],
            )
        else:
            required_states = VARIANT_REQUIRED_STATES[variant]

        result = evaluate_rule(
            rule_id=rule_id,
            mission_rules=mission_rules,
            observations=observations,
            eligible_sources=eligible_sources,
            evidence_refs=evidence_refs,
            required_states=required_states,
            trust_document=trust_document,
        )

        rule_results.append(result)

    mission_result = aggregate_mission(
        rule_results
    )

    return {
        "engine_version": ENGINE_VERSION,
        "draft_configuration": True,
        "variant": variant,
        "mission_id": bundle["mission_id"],
        "run_id": bundle["run_id"],
        "rule_results": rule_results,
        "mission_result": mission_result,
    }
