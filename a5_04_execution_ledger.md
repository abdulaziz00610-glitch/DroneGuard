# A5-04-AH — Compliance Variant Execution Ledger

## Environment
Repository: DroneGuard-A5
Branch: a5-02-ah
Evidence: TC5 synthetic POS-only test

## Original Evidence
Input: TC5_SYNTHETIC_POS_ONLY.BIN
Altitude: 110 m — Compliant
Geofence: Compliant
Output: tc5_original_baseline.csv

## Modified Evidence
Input: TC5_SYNTHETIC_POS_ONLY_MODIFIED.BIN
Altitude: 130 m — Violation
Geofence: Compliant
Output: tc5_modified_baseline.csv

## Integrity Verification
Original BIN input SHA-256 (previously recorded):
f5f51c1b90c1c106f28513ab05cd97613bac899dfd5c897d26086f8013112084

Modified BIN input SHA-256 (previously recorded):
61eb663d5a946143f4766b921039e0514c2b2dea87e52d0b335b8475c2af358d

## Limitations
Baseline compliance checks are complete, and BIN input hashes are recorded.
The C7 core decision engine has been implemented and committed.
The latest C7 regression suite passed all 49 tests (49 passed).

Integration of C7 with actual evidence and mission manifests remains
pending. Full B0-B3 comparative evaluation has not yet been performed.
Policy authentication, signed-Home verification, and independent
capture-time validation remain implementation gaps.

## Hash Verification Note
The original and modified CSV output hashes were independently
recomputed and match the values recorded in A5-05.

The original and modified BIN input files were not present in the
current checkout; therefore, their recorded SHA-256 hashes could
not be independently recomputed during this review.
