# A5-05-AH — Decision Results

## Evaluation Criteria
| Rule | Proposed threshold | Compliant condition |
|---|---:|---|
| Maximum altitude | 120 m | Altitude <= 120 m |
| Geofence radius | 150 m | Distance from authenticated Home <= 150 m |

These thresholds are proposed values from A5-03 and are not yet frozen
or approved.

## Original Evidence
Input: TC5_SYNTHETIC_POS_ONLY.BIN
Altitude: 110 m — Compliant
Geofence: Compliant
Output: tc5_original_baseline.csv
Output SHA-256:
05dd6c1ad0ee725f4a3510f908055f6d842991df50e2a3284dbfab93796bfdd0

## Modified Evidence
Input: TC5_SYNTHETIC_POS_ONLY_MODIFIED.BIN
Altitude: 130 m — Violation
Geofence: Compliant
Output: tc5_modified_baseline.csv
Output SHA-256:
8586ab9814beb21bde0b3b9ffb5bd0e83a2e633255e83e5f4bf02b5ddde819f2

## Limitations
These are baseline-only results.
B0-B3 evaluation and integrated C7 decisions remain pending.
No independent evaluation labels were accessed.

Operating-time compliance was not evaluated in these POS-only
baseline results.
