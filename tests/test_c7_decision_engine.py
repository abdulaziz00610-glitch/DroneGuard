
"""Complete tests for the consolidated DroneGuard C7 decision engine."""

import unittest

from scripts.c7_decision_engine import (
    C7ValidationError,
    _check_required_states,
    aggregate_mission,
    evaluate_mission,
    evaluate_rule,
    get_trust_state,
    is_trust_state_eligible,
    trust_scope_matches,
    validate_document,
    validate_input_identity,
)


SOURCE_BIN = "RUN-TEST-001:bin"
SOURCE_TLOG = "RUN-TEST-001:tlog"
MISSION_ID = "MSN-TEST-001"
RUN_ID = "RUN-TEST-001"


def make_trust_state(
    state,
    source_id=None,
    source_pair=None,
    scope_kind="whole_file",
    measurement=None,
    status="satisfied",
):
    """Create a trust-state fixture."""
    record = {
        "state": state,
        "status": status,
        "scope": {"kind": scope_kind},
        "evidence_refs": [{"source_id": source_id or SOURCE_BIN}],
    }

    if measurement is not None:
        record["scope"]["measurement"] = measurement

    if source_pair is not None:
        record["source_pair"] = list(source_pair)
        record.pop("evidence_refs", None)
        record["evidence_refs"] = [
            {"source_id": source_pair[0]},
            {"source_id": source_pair[1]},
        ]
    else:
        record["source_id"] = source_id or SOURCE_BIN

    return record


class TestValidation(unittest.TestCase):

    def test_bad_decision_schema(self):
        with self.assertRaises(C7ValidationError):
            validate_document({}, "decision.schema.json")

    def test_bad_policy_schema(self):
        with self.assertRaises(C7ValidationError):
            validate_document({}, "mission_rules.schema.json")

    def test_matching_identity(self):
        policy = {
            "mission_id": MISSION_ID,
            "planned_run_ids": [RUN_ID],
        }
        bundle = {
            "mission_id": MISSION_ID,
            "run_id": RUN_ID,
        }
        trust = {
            "mission_id": MISSION_ID,
            "run_id": RUN_ID,
        }

        self.assertTrue(
            validate_input_identity(policy, bundle, trust)
        )

    def test_mission_mismatch(self):
        policy = {
            "mission_id": MISSION_ID,
            "planned_run_ids": [RUN_ID],
        }
        bundle = {
            "mission_id": "MSN-OTHER-001",
            "run_id": RUN_ID,
        }
        trust = {
            "mission_id": MISSION_ID,
            "run_id": RUN_ID,
        }

        with self.assertRaises(C7ValidationError):
            validate_input_identity(policy, bundle, trust)

    def test_run_mismatch(self):
        policy = {
            "mission_id": MISSION_ID,
            "planned_run_ids": [RUN_ID],
        }
        bundle = {
            "mission_id": MISSION_ID,
            "run_id": RUN_ID,
        }
        trust = {
            "mission_id": MISSION_ID,
            "run_id": "RUN-OTHER-001",
        }

        with self.assertRaises(C7ValidationError):
            validate_input_identity(policy, bundle, trust)


class TestTrust(unittest.TestCase):

    def setUp(self):
        self.good = make_trust_state(
            "integrity",
            source_id=SOURCE_BIN,
        )
        self.doc = {"states": [self.good]}

    def test_lookup(self):
        self.assertEqual(
            get_trust_state(
                self.doc,
                "integrity",
                SOURCE_BIN,
            ),
            self.good,
        )

    def test_missing_lookup(self):
        self.assertIsNone(
            get_trust_state(
                self.doc,
                "temporal_coverage",
            )
        )

    def test_duplicate_lookup_rejected(self):
        with self.assertRaises(C7ValidationError):
            get_trust_state(
                {"states": [self.good, self.good]},
                "integrity",
                SOURCE_BIN,
            )

    def test_source_pair_lookup(self):
        state = make_trust_state(
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            scope_kind="aligned_overlap",
            measurement="position",
        )

        found = get_trust_state(
            {"states": [state]},
            "source_consistency",
            source_pair=[SOURCE_TLOG, SOURCE_BIN],
        )

        self.assertEqual(found, state)

    def test_good_state_eligible(self):
        self.assertTrue(
            is_trust_state_eligible(self.good)
        )

    def test_failed_not_eligible(self):
        state = dict(self.good, status="failed")

        self.assertFalse(
            is_trust_state_eligible(state)
        )

    def test_unknown_not_eligible(self):
        state = dict(self.good, status="unknown")

        self.assertFalse(
            is_trust_state_eligible(state)
        )

    def test_missing_not_eligible(self):
        self.assertFalse(
            is_trust_state_eligible(None)
        )

    def test_unknown_scope_not_eligible(self):
        state = dict(
            self.good,
            scope={"kind": "unknown"},
        )

        self.assertFalse(
            is_trust_state_eligible(state)
        )

    def test_no_refs_not_eligible(self):
        state = dict(self.good)
        state.pop("evidence_refs")

        self.assertFalse(
            is_trust_state_eligible(state)
        )

    def test_scope_matches(self):
        self.assertTrue(
            trust_scope_matches(
                self.good,
                "whole_file",
            )
        )

    def test_scope_kind_mismatch(self):
        self.assertFalse(
            trust_scope_matches(
                self.good,
                "whole_run",
            )
        )

    def test_measurement_mismatch(self):
        state = make_trust_state(
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            scope_kind="aligned_overlap",
            measurement="position",
        )

        self.assertFalse(
            trust_scope_matches(
                state,
                "aligned_overlap",
                "altitude",
            )
        )

    def test_missing_scope_kind_rejected(self):
        state = dict(
            self.good,
            scope={},
        )

        self.assertFalse(
            is_trust_state_eligible(state)
        )

    def test_invalid_scope_kind_rejected(self):
        state = dict(
            self.good,
            scope={"kind": "invalid_scope"},
        )

        self.assertFalse(
            is_trust_state_eligible(state)
        )

    def test_source_consistency_measurement_lookup(self):
        position_state = make_trust_state(
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            scope_kind="aligned_overlap",
            measurement="position",
        )

        altitude_state = make_trust_state(
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            scope_kind="aligned_overlap",
            measurement="altitude",
        )

        document = {
            "states": [
                position_state,
                altitude_state,
            ]
        }

        found = get_trust_state(
            document,
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            required_measurement="position",
        )

        self.assertEqual(found, position_state)

    def test_wrong_measurement_returns_none(self):
        state = make_trust_state(
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            scope_kind="aligned_overlap",
            measurement="position",
        )

        found = get_trust_state(
            {"states": [state]},
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            required_measurement="altitude",
        )

        self.assertIsNone(found)

    def test_multiple_measurements_can_coexist(self):
        position_state = make_trust_state(
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            scope_kind="aligned_overlap",
            measurement="position",
        )

        altitude_state = make_trust_state(
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            scope_kind="aligned_overlap",
            measurement="altitude",
        )

        document = {
            "states": [
                position_state,
                altitude_state,
            ]
        }

        position = get_trust_state(
            document,
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            required_measurement="position",
        )

        altitude = get_trust_state(
            document,
            "source_consistency",
            source_pair=[SOURCE_BIN, SOURCE_TLOG],
            required_measurement="altitude",
        )

        self.assertEqual(position, position_state)
        self.assertEqual(altitude, altitude_state)


class TestRules(unittest.TestCase):

    def setUp(self):
        self.policy = {
            "rules": {
                "altitude": {
                    "max_altitude_m": 120,
                    "altitude_reference": "relative_home",
                },
                "geofence": {
                    "shape": "circle",
                    "center": {
                        "lat_deg": 24.7,
                        "lon_deg": 46.7,
                    },
                    "radius_m": 150,
                },
                "operating_time": {
                    "window_start_local": "18:00",
                    "window_end_local": "21:00",
                    "timezone": "Asia/Riyadh",
                    "applies_to": "armed_period",
                },
            }
        }

        self.sources = [SOURCE_BIN]

        self.refs = [
            {
                "source_id": SOURCE_BIN,
                "file_sha256": "a" * 64,
            }
        ]

    def run_rule(self, rule, observations, policy=None):
        return evaluate_rule(
            rule,
            policy or self.policy,
            observations,
            self.sources,
            self.refs,
        )

    def test_altitude_breach(self):
        result = self.run_rule(
            "altitude",
            {"max_altitude_m": 130},
        )

        self.assertEqual(
            result["outcome"],
            "violation",
        )

    def test_altitude_compliant(self):
        result = self.run_rule(
            "altitude",
            {
                "max_altitude_m": 110,
                "coverage_complete": True,
            },
        )

        self.assertEqual(
            result["outcome"],
            "compliant",
        )

    def test_altitude_incomplete(self):
        result = self.run_rule(
            "altitude",
            {"max_altitude_m": 110},
        )

        self.assertEqual(
            result["outcome"],
            "inconclusive",
        )

    def test_altitude_missing(self):
        result = self.run_rule(
            "altitude",
            {},
        )

        self.assertEqual(
            result["outcome"],
            "inconclusive",
        )

    def test_amsl_not_supported(self):
        policy = {
            "rules": dict(
                self.policy["rules"],
                altitude={
                    "max_altitude_m": 120,
                    "altitude_reference": "amsl",
                },
            )
        }

        result = self.run_rule(
            "altitude",
            {"max_altitude_m": 100},
            policy,
        )

        self.assertEqual(
            result["outcome"],
            "inconclusive",
        )

    def test_no_source_inconclusive(self):
        result = evaluate_rule(
            "altitude",
            self.policy,
            {"max_altitude_m": 100},
            [],
            self.refs,
        )

        self.assertEqual(
            result["outcome"],
            "inconclusive",
        )

    def test_home_fence_inconclusive(self):
        policy = {
            "rules": dict(
                self.policy["rules"],
                geofence={
                    "shape": "circle",
                    "center": "home",
                    "radius_m": 150,
                },
            )
        }

        result = self.run_rule(
            "geofence",
            {"max_distance_from_center_m": 100},
            policy,
        )

        self.assertEqual(
            result["outcome"],
            "inconclusive",
        )

    def test_fixed_fence_breach(self):
        result = self.run_rule(
            "geofence",
            {"max_distance_from_center_m": 160},
        )

        self.assertEqual(
            result["outcome"],
            "violation",
        )

    def test_fixed_fence_compliant_with_coverage(self):
        result = self.run_rule(
            "geofence",
            {
                "max_distance_from_center_m": 100,
                "coverage_complete": True,
            },
        )

        self.assertEqual(
            result["outcome"],
            "compliant",
        )

    def test_operating_time_disarm_at_2100_is_violation(self):
        observations = {
            "armed_start_utc": "2026-12-08T17:00:00Z",
            "armed_end_utc": "2026-12-08T18:00:00Z",
            "independent_time_verified": True,
        }

        result = self.run_rule("operating_time", observations)

        self.assertEqual(result["outcome"], "violation")

    def test_overnight_evening_interval_is_compliant(self):
        policy = {
            "rules": dict(
                self.policy["rules"],
                operating_time={
                    "window_start_local": "22:00",
                    "window_end_local": "02:00",
                    "timezone": "Asia/Riyadh",
                    "applies_to": "armed_period",
                },
            )
        }

        observations = {
            "armed_start_utc": "2026-12-08T19:15:00Z",
            "armed_end_utc": "2026-12-08T19:45:00Z",
            "independent_time_verified": True,
        }

        result = self.run_rule("operating_time", observations, policy)

        self.assertEqual(result["outcome"], "compliant")

    def test_overnight_after_midnight_interval_is_compliant(self):
        policy = {
            "rules": dict(
                self.policy["rules"],
                operating_time={
                    "window_start_local": "22:00",
                    "window_end_local": "02:00",
                    "timezone": "Asia/Riyadh",
                    "applies_to": "armed_period",
                },
            )
        }

        observations = {
            "armed_start_utc": "2026-12-08T21:30:00Z",
            "armed_end_utc": "2026-12-08T22:00:00Z",
            "independent_time_verified": True,
        }

        result = self.run_rule("operating_time", observations, policy)

        self.assertEqual(result["outcome"], "compliant")

    def test_operating_time_compliant_with_independent_clock(self):
        observations = {
            "armed_start_utc": "2026-12-08T15:00:00Z",
            "armed_end_utc": "2026-12-08T17:00:00Z",
            "independent_time_verified": True,
        }

        result = self.run_rule(
            "operating_time",
            observations,
        )

        self.assertEqual(
            result["outcome"],
            "compliant",
        )

    def test_operating_time_without_independent_clock(self):
        observations = {
            "armed_start_utc": "2026-12-08T15:00:00Z",
            "armed_end_utc": "2026-12-08T17:00:00Z",
        }

        result = self.run_rule(
            "operating_time",
            observations,
        )

        self.assertEqual(
            result["outcome"],
            "inconclusive",
        )

    def test_unknown_rule_rejected(self):
        with self.assertRaises(C7ValidationError):
            self.run_rule(
                "other",
                {},
            )

    def test_overnight_window_month_end(self):
        policy = {
            "rules": dict(
                self.policy["rules"],
                operating_time={
                    "window_start_local": "22:00",
                    "window_end_local": "02:00",
                    "timezone": "Asia/Riyadh",
                    "applies_to": "armed_period",
                },
            )
        }

        observations = {
            "armed_start_utc": "2026-01-31T19:00:00Z",
            "armed_end_utc": "2026-01-31T22:00:00Z",
            "independent_time_verified": True,
        }

        result = self.run_rule(
            "operating_time",
            observations,
            policy,
        )

        self.assertEqual(
            result["outcome"],
            "compliant",
        )

    def test_overnight_window_year_end(self):
        policy = {
            "rules": dict(
                self.policy["rules"],
                operating_time={
                    "window_start_local": "22:00",
                    "window_end_local": "02:00",
                    "timezone": "Asia/Riyadh",
                    "applies_to": "armed_period",
                },
            )
        }

        observations = {
            "armed_start_utc": "2026-12-31T19:00:00Z",
            "armed_end_utc": "2026-12-31T22:00:00Z",
            "independent_time_verified": True,
        }

        result = self.run_rule(
            "operating_time",
            observations,
            policy,
        )

        self.assertEqual(
            result["outcome"],
            "compliant",
        )


    def test_operating_time_unverified_outside_window_is_inconclusive(self):
        observations = {
            "armed_start_utc": "2026-12-08T18:05:00Z",
            "armed_end_utc": "2026-12-08T18:10:00Z",
            "independent_time_verified": False,
        }

        result = self.run_rule("operating_time", observations)

        self.assertEqual(result["outcome"], "inconclusive")

    def test_operating_time_verified_outside_window_is_violation(self):
        observations = {
            "armed_start_utc": "2026-12-08T18:05:00Z",
            "armed_end_utc": "2026-12-08T18:10:00Z",
            "independent_time_verified": True,
        }

        result = self.run_rule("operating_time", observations)

        self.assertEqual(result["outcome"], "violation")

    def test_operating_time_missing_verification_outside_window_is_inconclusive(self):
        observations = {
            "armed_start_utc": "2026-12-08T18:05:00Z",
            "armed_end_utc": "2026-12-08T18:10:00Z",
        }

        result = self.run_rule("operating_time", observations)

        self.assertEqual(result["outcome"], "inconclusive")


class TestAggregationAndTrustGate(unittest.TestCase):

    def test_violation_dominates(self):
        result = aggregate_mission([
            {"outcome": "compliant"},
            {"outcome": "violation"},
        ])

        self.assertEqual(
            result["outcome"],
            "violation",
        )

    def test_all_compliant(self):
        result = aggregate_mission([
            {"outcome": "compliant"},
            {"outcome": "compliant"},
        ])

        self.assertEqual(
            result["outcome"],
            "compliant",
        )

    def test_inconclusive_remains_inconclusive(self):
        result = aggregate_mission([
            {"outcome": "compliant"},
            {"outcome": "inconclusive"},
        ])

        self.assertEqual(
            result["outcome"],
            "inconclusive",
        )

    def test_empty_aggregation_rejected(self):
        with self.assertRaises(C7ValidationError):
            aggregate_mission([])

    def test_required_trust_state_missing_blocks_result(self):
        policy = {
            "rules": {
                "altitude": {
                    "max_altitude_m": 120,
                    "altitude_reference": "relative_home",
                }
            }
        }

        result = evaluate_rule(
            "altitude",
            policy,
            {
                "max_altitude_m": 100,
                "coverage_complete": True,
            },
            [SOURCE_BIN],
            [{"source_id": SOURCE_BIN}],
            ["integrity"],
            {"states": []},
        )

        self.assertEqual(
            result["outcome"],
            "inconclusive",
        )

    def test_required_trust_state_satisfied_allows_evaluation(self):
        policy = {
            "rules": {
                "altitude": {
                    "max_altitude_m": 120,
                    "altitude_reference": "relative_home",
                }
            }
        }

        trust = {
            "states": [
                make_trust_state(
                    "integrity",
                    source_id=SOURCE_BIN,
                )
            ]
        }

        result = evaluate_rule(
            "altitude",
            policy,
            {
                "max_altitude_m": 100,
                "coverage_complete": True,
            },
            [SOURCE_BIN],
            [{"source_id": SOURCE_BIN}],
            ["integrity"],
            trust,
        )

        self.assertEqual(
            result["outcome"],
            "compliant",
        )


    def test_required_source_consistency_filters_by_measurement(self):
        trust_document = {
            "states": [
                make_trust_state(
                    "source_consistency",
                    source_pair=[SOURCE_BIN, SOURCE_TLOG],
                    scope_kind="aligned_overlap",
                    measurement="position",
                ),
                make_trust_state(
                    "source_consistency",
                    source_pair=[SOURCE_BIN, SOURCE_TLOG],
                    scope_kind="aligned_overlap",
                    measurement="altitude",
                ),
            ]
        }

        sources = [SOURCE_BIN, SOURCE_TLOG]
        required = ["source_consistency"]

        self.assertTrue(
            _check_required_states(
                trust_document,
                sources,
                required,
                required_measurement="position",
            )
        )

        self.assertTrue(
            _check_required_states(
                trust_document,
                sources,
                required,
                required_measurement="altitude",
            )
        )

        self.assertFalse(
            _check_required_states(
                trust_document,
                sources,
                required,
                required_measurement="time",
            )
        )


class TestMissionEvaluation(unittest.TestCase):

    def setUp(self):
        self.policy = {
            "mission_id": MISSION_ID,
            "planned_run_ids": [RUN_ID],
            "rules": {
                "altitude": {
                    "max_altitude_m": 120,
                    "altitude_reference": "relative_home",
                },
                "geofence": {
                    "shape": "circle",
                    "center": {
                        "lat_deg": 24.7,
                        "lon_deg": 46.7,
                    },
                    "radius_m": 150,
                },
                "operating_time": {
                    "window_start_local": "18:00",
                    "window_end_local": "21:00",
                    "timezone": "Asia/Riyadh",
                    "applies_to": "armed_period",
                },
            },
        }

        self.bundle = {
            "mission_id": MISSION_ID,
            "run_id": RUN_ID,
        }

        self.trust = {
            "mission_id": MISSION_ID,
            "run_id": RUN_ID,
            "states": [],
        }

        self.observations = {
            "altitude": {
                "max_altitude_m": 100,
                "coverage_complete": True,
            },
            "geofence": {
                "max_distance_from_center_m": 100,
                "coverage_complete": True,
            },
            "operating_time": {
                "armed_start_utc": "2026-12-08T15:00:00Z",
                "armed_end_utc": "2026-12-08T17:00:00Z",
                "independent_time_verified": True,
            },
        }

        self.evidence = {
            rule_id: {
                "source_ids": [SOURCE_BIN],
                "evidence_refs": [
                    {
                        "source_id": SOURCE_BIN,
                        "file_sha256": "a" * 64,
                    }
                ],
            }
            for rule_id in (
                "altitude",
                "geofence",
                "operating_time",
            )
        }

    def test_rule_only_variant(self):
        result = evaluate_mission(
            self.policy,
            self.bundle,
            self.trust,
            self.observations,
            self.evidence,
            variant="rule_only",
        )

        self.assertEqual(
            result["variant"],
            "rule_only",
        )

        self.assertEqual(
            len(result["rule_results"]),
            3,
        )

        self.assertEqual(
            result["mission_result"]["outcome"],
            "compliant",
        )

    def test_unknown_variant_rejected(self):
        with self.assertRaises(C7ValidationError):
            evaluate_mission(
                self.policy,
                self.bundle,
                self.trust,
                self.observations,
                self.evidence,
                variant="invalid_variant",
            )


if __name__ == "__main__":
    unittest.main()
