"""Tests for the consolidated DroneGuard C7 decision engine."""
import unittest
from scripts.c7_decision_engine import (
    C7ValidationError, aggregate_mission, evaluate_rule, get_trust_state,
    is_trust_state_eligible, trust_scope_matches, validate_document,
    validate_input_identity,
)


class TestValidation(unittest.TestCase):
    def test_bad_decision_schema(self):
        with self.assertRaises(C7ValidationError):
            validate_document({}, "decision.schema.json")

    def test_bad_policy_schema(self):
        with self.assertRaises(C7ValidationError):
            validate_document({}, "mission_rules.schema.json")

    def test_matching_identity(self):
        p = {"mission_id": "MSN-TEST-001", "planned_run_ids": ["RUN-TEST-001"]}
        b = {"mission_id": "MSN-TEST-001", "run_id": "RUN-TEST-001"}
        t = {"mission_id": "MSN-TEST-001", "run_id": "RUN-TEST-001"}
        self.assertTrue(validate_input_identity(p, b, t))

    def test_mission_mismatch(self):
        p = {"mission_id": "MSN-TEST-001", "planned_run_ids": ["RUN-TEST-001"]}
        b = {"mission_id": "MSN-OTHER-001", "run_id": "RUN-TEST-001"}
        t = {"mission_id": "MSN-TEST-001", "run_id": "RUN-TEST-001"}
        with self.assertRaises(C7ValidationError):
            validate_input_identity(p, b, t)

    def test_run_mismatch(self):
        p = {"mission_id": "MSN-TEST-001", "planned_run_ids": ["RUN-TEST-001"]}
        b = {"mission_id": "MSN-TEST-001", "run_id": "RUN-TEST-001"}
        t = {"mission_id": "MSN-TEST-001", "run_id": "RUN-OTHER-001"}
        with self.assertRaises(C7ValidationError):
            validate_input_identity(p, b, t)


class TestTrust(unittest.TestCase):
    def setUp(self):
        self.good = {
            "state": "integrity", "status": "satisfied",
            "source_id": "RUN-TEST-001:bin",
            "scope": {"kind": "whole_file"},
            "evidence_refs": [{"source_id": "RUN-TEST-001:bin"}],
        }
        self.doc = {"states": [self.good]}

    def test_lookup(self):
        self.assertEqual(get_trust_state(self.doc, "integrity",
                                         "RUN-TEST-001:bin"), self.good)

    def test_missing_lookup(self):
        self.assertIsNone(get_trust_state(self.doc, "temporal_coverage"))

    def test_duplicate_lookup_rejected(self):
        with self.assertRaises(C7ValidationError):
            get_trust_state({"states": [self.good, self.good]}, "integrity",
                            "RUN-TEST-001:bin")

    def test_source_pair_lookup(self):
        state = {"state": "source_consistency",
                 "source_pair": ["RUN-TEST-001:bin", "RUN-TEST-001:tlog"]}
        found = get_trust_state({"states": [state]}, "source_consistency",
                                source_pair=["RUN-TEST-001:tlog", "RUN-TEST-001:bin"])
        self.assertEqual(found, state)

    def test_good_state_eligible(self):
        self.assertTrue(is_trust_state_eligible(self.good))

    def test_failed_not_eligible(self):
        self.assertFalse(is_trust_state_eligible(dict(self.good, status="failed")))

    def test_unknown_not_eligible(self):
        self.assertFalse(is_trust_state_eligible(dict(self.good, status="unknown")))

    def test_missing_not_eligible(self):
        self.assertFalse(is_trust_state_eligible(None))

    def test_unknown_scope_not_eligible(self):
        state = dict(self.good, scope={"kind": "unknown"})
        self.assertFalse(is_trust_state_eligible(state))

    def test_no_refs_not_eligible(self):
        state = dict(self.good)
        state.pop("evidence_refs")
        self.assertFalse(is_trust_state_eligible(state))

    def test_scope_matches(self):
        self.assertTrue(trust_scope_matches(self.good, "whole_file"))

    def test_scope_kind_mismatch(self):
        self.assertFalse(trust_scope_matches(self.good, "whole_run"))

    def test_measurement_mismatch(self):
        state = dict(self.good, scope={"kind": "aligned_overlap", "measurement": "position"})
        self.assertFalse(trust_scope_matches(state, "aligned_overlap", "altitude"))


class TestRules(unittest.TestCase):
    def setUp(self):
        self.policy = {"rules": {
            "altitude": {"max_altitude_m": 120, "altitude_reference": "relative_home"},
            "geofence": {"shape": "circle", "center": {"lat_deg": 24.7, "lon_deg": 46.7},
                         "radius_m": 150},
            "operating_time": {"window_start_local": "18:00", "window_end_local": "21:00",
                               "timezone": "Asia/Riyadh", "applies_to": "armed_period"},
        }}
        self.sources = ["RUN-TEST-001:bin"]
        self.refs = [{"source_id": "RUN-TEST-001:bin", "file_sha256": "a" * 64}]

    def run_rule(self, rule, obs, policy=None):
        return evaluate_rule(rule, policy or self.policy, obs, self.sources, self.refs)

    def test_altitude_breach(self):
        self.assertEqual(self.run_rule("altitude", {"max_altitude_m": 130})["outcome"], "violation")

    def test_altitude_compliant(self):
        self.assertEqual(self.run_rule("altitude", {"max_altitude_m": 110, "coverage_complete": True})["outcome"], "compliant")

    def test_altitude_incomplete(self):
        self.assertEqual(self.run_rule("altitude", {"max_altitude_m": 110})["outcome"], "inconclusive")

    def test_altitude_missing(self):
        self.assertEqual(self.run_rule("altitude", {})["outcome"], "inconclusive")

    def test_amsl_not_supported(self):
        p = {"rules": dict(self.policy["rules"], altitude={"max_altitude_m": 120, "altitude_reference": "amsl"})}
        self.assertEqual(self.run_rule("altitude", {"max_altitude_m": 100}, p)["outcome"], "inconclusive")

    def test_no_source_inconclusive(self):
        result = evaluate_rule("altitude", self.policy, {"max_altitude_m": 100},
                               [], self.refs)
        self.assertEqual(result["outcome"], "inconclusive")

    def test_home_fence_inconclusive(self):
        p = {"rules": dict(self.policy["rules"], geofence={"shape": "circle", "center": "home", "radius_m": 150})}
        self.assertEqual(self.run_rule("geofence", {"max_distance_from_center_m": 100}, p)["outcome"], "inconclusive")

    def test_fixed_fence_breach(self):
        self.assertEqual(self.run_rule("geofence", {"max_distance_from_center_m": 160})["outcome"], "violation")

    def test_fixed_fence_compliant_with_coverage(self):
        self.assertEqual(self.run_rule("geofence", {"max_distance_from_center_m": 100, "coverage_complete": True})["outcome"], "compliant")

    def test_operating_time_compliant_with_independent_clock(self):
        obs = {"armed_start_utc": "2026-12-08T15:00:00Z",
               "armed_end_utc": "2026-12-08T17:00:00Z",
               "independent_time_verified": True}
        self.assertEqual(self.run_rule("operating_time", obs)["outcome"], "compliant")

    def test_operating_time_without_independent_clock(self):
        obs = {"armed_start_utc": "2026-12-08T15:00:00Z",
               "armed_end_utc": "2026-12-08T17:00:00Z"}
        self.assertEqual(self.run_rule("operating_time", obs)["outcome"], "inconclusive")

    def test_unknown_rule_rejected(self):
        with self.assertRaises(C7ValidationError):
            self.run_rule("other", {})


class TestAggregationAndTrustGate(unittest.TestCase):
    def test_violation_dominates(self):
        self.assertEqual(aggregate_mission([{"outcome": "compliant"},
                                            {"outcome": "violation"}])["outcome"], "violation")

    def test_all_compliant(self):
        self.assertEqual(aggregate_mission([{"outcome": "compliant"},
                                            {"outcome": "compliant"}])["outcome"], "compliant")

    def test_inconclusive_remains_inconclusive(self):
        self.assertEqual(aggregate_mission([{"outcome": "compliant"},
                                            {"outcome": "inconclusive"}])["outcome"], "inconclusive")

    def test_empty_aggregation_rejected(self):
        with self.assertRaises(C7ValidationError):
            aggregate_mission([])

    def test_required_trust_state_missing_blocks_result(self):
        policy = {"rules": {"altitude": {"max_altitude_m": 120,
                                         "altitude_reference": "relative_home"}}}
        result = evaluate_rule("altitude", policy, {"max_altitude_m": 100,
            "coverage_complete": True}, ["RUN-TEST-001:bin"],
            [{"source_id": "RUN-TEST-001:bin"}], ["integrity"], {"states": []})
        self.assertEqual(result["outcome"], "inconclusive")

    def test_required_trust_state_satisfied_allows_evaluation(self):
        policy = {"rules": {"altitude": {"max_altitude_m": 120,
                                         "altitude_reference": "relative_home"}}}
        trust = {"states": [{
            "state": "integrity", "status": "satisfied",
            "source_id": "RUN-TEST-001:bin", "scope": {"kind": "whole_file"},
            "evidence_refs": [{"source_id": "RUN-TEST-001:bin"}],
        }]}
        result = evaluate_rule("altitude", policy, {"max_altitude_m": 100,
            "coverage_complete": True}, ["RUN-TEST-001:bin"],
            [{"source_id": "RUN-TEST-001:bin"}], ["integrity"], trust)
        self.assertEqual(result["outcome"], "compliant")


if __name__ == "__main__":
    unittest.main()
