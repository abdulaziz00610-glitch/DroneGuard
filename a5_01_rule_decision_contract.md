# A5-01-AH — Rule Decision Contract

Status: Draft for team review
Interface baseline: DroneGuard v0.3 (not frozen)
Owner: C7 Decision Engine

## 1. Purpose

Define consistent rule-level and mission-level decisions for altitude,
geofence, and operating-time compliance. Every decision must be traceable
to the applicable mission policy, evidence sources, trust assessments,
and reason codes.

## 2. Rule outcomes

Only three outcomes are permitted:

- COMPLIANT: Eligible evidence covers the required scope and confirms
  that the rule was satisfied.
- VIOLATION: Eligible evidence confirms that the rule was breached.
- INCONCLUSIVE: Evidence is insufficient, unavailable, untrusted,
  conflicting, or unable to establish the required scope.

N/A is not a valid DroneGuard decision outcome.

## 3. Rule decision conditions

Evaluate each rule independently.

1. If mission-policy authenticity or policy-to-run binding cannot be
   verified, return INCONCLUSIVE.
2. If required evidence is missing, has failed or unknown required trust
   states, or does not cover the required scope, return INCONCLUSIVE.
3. If eligible evidence confirms a breach, return VIOLATION.
4. If eligible evidence covers the required scope and confirms compliance,
   return COMPLIANT.
5. If evidence sources conflict and the conflict cannot be resolved,
   return INCONCLUSIVE.

Unknown trust states must never be treated as satisfied.

## 4. Mission aggregation

Proposed aggregation identifier: ANY_VIOLATION_ALL_COMPLIANT_V1

- If any rule is VIOLATION, mission outcome is VIOLATION.
- If all required rules are COMPLIANT, mission outcome is COMPLIANT.
- Otherwise, mission outcome is INCONCLUSIVE.

All three required rules must be represented:
altitude, geofence, and operating_time.

## 5. Evaluation variants

Use the existing v0.3 variant identifiers:

| Variant | Intended configuration |
|---|---|
| rule_only | B0 — Rules only |
| integrity_only | B1 — Rules plus integrity checks |
| cross_log_only | B2 — Rules plus cross-source checks |
| full | B3 — Full DroneGuard design |

The same mission policy, rule evaluator, and test cases should be used
across variants. The security controls enabled by each variant must be
documented and frozen before comparative evaluation.

## 6. Evidence eligibility

Evidence must be associated with the correct mission and run.

Before relying on a source, the implementation must assess the applicable
trust dimensions:

- Integrity
- Collection time
- Temporal coverage
- Measurement quality
- Source consistency

A source must not be considered eligible merely because it appears in
the evidence bundle or has a valid file hash.

Trust assessments must be relevant to the rule, source, measurement,
and time or record scope being evaluated.

## 7. Policy and Home authentication

The mission policy must be authenticated using the approved Ed25519
verification key and its trusted, pinned public-key fingerprint.

The verifier must check policy integrity, signature validity, mission
identity, run binding, and policy hash.

For geofence evaluation using Home, the Home coordinate must be bound
to an authenticated mission reference, such as the approved arming-time
Home position. A runtime or evidence-source Home value must not silently
replace the approved reference.

The current v0.3 schemas do not explicitly enforce all these conditions.
The required signed-Home representation and verification procedure
remain open implementation items.

## 8. Time validation

UTC timestamps must use RFC 3339 format ending in Z.

Receipt time, manifest signing time, and file hashing time must not be
treated as proof of evidence capture time.

Operating-time compliance requires an independently recorded reference
for the armed period. The proposed test reference is the host computer's
NTP-synchronized clock, recorded in UTC and converted using the approved
mission timezone.

Boot-relative timestamps alone do not establish independent UTC time.

## 9. Reason codes

Proposed reason-code categories:

- POLICY_SIGNATURE_INVALID
- POLICY_BINDING_INVALID
- SIGNED_HOME_UNVERIFIED
- EVIDENCE_MISSING
- EVIDENCE_HASH_MISMATCH
- TRUST_STATE_FAILED
- TRUST_STATE_UNKNOWN
- TEMPORAL_COVERAGE_INSUFFICIENT
- MEASUREMENT_QUALITY_INSUFFICIENT
- SOURCE_CONFLICT
- RULE_BREACH_CONFIRMED
- RULE_COMPLIANCE_CONFIRMED

Final codes and their exact meanings require team approval.

## 10. Current implementation gaps

- The integrated C7 decision engine is not implemented.
- Existing semantic validation does not enforce the complete C/V/I logic.
- Mission aggregation is not fully enforced.
- Signed Home authentication is not explicitly represented in v0.3.
- Independent capture-time verification is not implemented.
- Final thresholds and evidence eligibility profiles are not frozen.
- B0-B3 comparative validation remains pending.

## 11. Approval required

The team must confirm the aggregation rule, variant configuration,
required trust states per variant, reason-code catalogue, signed-Home
representation, independent-time procedure, and frozen thresholds.

This document records the proposed contract. It does not claim that
these requirements have been implemented or experimentally validated.
