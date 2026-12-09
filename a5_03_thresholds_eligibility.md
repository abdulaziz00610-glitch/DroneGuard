# A5-03-AH --- Thresholds and Evidence Eligibility

**DroneGuard A5 \| Draft freeze package \| 8 December 2026**\
**Owner:** Abdulaziz Alhashel\
**Branch reviewed:** `a5-02-ah`\
**C7 commit reviewed:** `9a3918e`\
**Status:** Technical proposal prepared; team approvals and development
calibration still required before this can be marked frozen.

## 1. Purpose

Freeze the mission-rule limits, evidence-eligibility rules, B0--B3 gate
configuration, threshold profile, Home/policy binding requirements, and
capture-time handling before held-out evaluation.

This document separates: - values already specified in A4 rule design; -
Rev7 calibration candidates that must be checked on development data; -
decisions that require MQ/FZ/team approval; - capabilities present in
the current C7 engine versus remaining integration work.

No held-out labels may be exposed to the evaluator before raw outputs
for the relevant case have been captured and sealed.

## 2. Mission-rule limits

| Rule | Proposed policy value | Compliant boundary | Violation |
|---|---|---|---|
| Altitude | 120 m relative to authenticated Home | `observed_altitude <= 120 m` | `observed_altitude > 120 m` |
| Geofence | 150 m circular radius from authenticated Home | `distance <= 150 m` | `distance > 150 m` |
| Operating time | 18:00–21:00, `Asia/Riyadh` (UTC+03:00), `[18:00, 21:00)` | Entire armed interval fits within the window | Any armed time outside the window |

These are the A4-08 rule-contract values. The current
`mission_rules.schema.json` supports altitude, geofence, and
operating-time values, but its description still labels v0.3 as draft
and not frozen. The current engine evaluates normalized observations; it
does not itself authenticate Home or independently establish capture
time.

### Operating-time decision rule

-   The whole armed period must be within the approved window.
-   Arm and disarm events must be supported by trustworthy event-time
    evidence.
-   Convert UTC timestamps to the policy's IANA timezone
    (`Asia/Riyadh`); do not hard-code a UTC offset in place of the
    timezone identifier.
-   If capture time, clock provenance, or uncertainty is
    missing/untrusted, set collection-time status to `Unknown`; do not
    infer a violation from missing time.
-   A timestamp whose uncertainty interval overlaps an authorization
    boundary cannot support a conclusive time decision.
-   Receipt time, checkpoint creation/receipt time, manifest signing
    time, and file hashing time are not capture time.

## 3. Evidence eligibility profile

Assess each trust state at the narrowest scope supported by the
evidence: source, message/segment, measurement, rule, and time interval.
The five trust dimensions are:

1.  **Integrity/authenticity** --- evidence matches an authenticated
    reference; required signatures and key context are valid.
2.  **Collection time** --- capture/event-time provenance and clock
    basis are credible for the inference.
3.  **Temporal coverage/anchoring** --- the required records or segments
    cover the applicable interval.
4.  **Measurement quality** --- required values, units, references,
    sensor fields, and plausibility checks are valid.
5.  **Source consistency** --- no unresolved material conflict remains
    for the measurement/rule/interval.

### Eligibility rules

-   Trust status is `satisfied`, `failed`, or `unknown`; `unknown` is
    never treated as `satisfied`.
-   A required `failed` or `unknown` criterion excludes only the
    affected evidence from that inference. Continue with eligible
    alternative evidence.
-   A source-consistency state is pair-scoped and measurement-scoped.
    Position consistency must not satisfy altitude or time consistency.
-   Do not treat onboard and ground-station logs from the same flight
    controller as independent corroboration.
-   A matching SHA-256 digest proves a match to its trusted reference,
    not sensor truth.
-   A valid signature authenticates the signed bytes under the trusted
    key; it does not prove the data was truthful before signing.
-   A security alert or sensor discrepancy is not, by itself, a
    mission-rule violation.
-   An unresolved material conflict blocks a conclusive result for the
    affected rule/inference.

### Rule-specific minimum eligibility

  --------------------------------------------------------------------------------
  Trust dimension   Altitude                   Geofence          Operating time
  ----------------- -------------------------- ----------------- -----------------
  Integrity         Satisfied for each used    Satisfied for     Satisfied for
                    source/record against a    each used         used
                    trusted reference          source/record     arm/disarm/time
                                               against a trusted evidence
                                               reference         

  Collection time   Bound to this run;         Bound to this     Independent time
                    reliable event timing for  run; reliable     reference;
                    the inference              event timing for  minute-level rule
                                               the inference     interpretation

  Temporal coverage Compliant: full armed      Compliant: full   Authenticated arm
                    period; Violation:         armed period;     and disarm events
                    reliable breach interval   Violation:        covering the
                                               reliable breach   entire armed
                                               interval          interval

  Measurement       Valid vertical estimate,   Valid horizontal  No separate
  quality           e.g. `EKF_POS_VERT_ABS`,   estimate, 3D GPS  sensor-quality
                    plausible and in the       fix where         gate; valid time
                    approved Home-relative     required,         evidence is
                    reference                  plausible         required
                                               position          

  Source            No unresolved material     No unresolved     No unresolved
  consistency       altitude conflict          material position material time
                                               conflict          conflict
  --------------------------------------------------------------------------------

A violation requires eligible evidence over the breach interval; it does
not require full-flight coverage. A compliant result requires sufficient
eligible evidence covering the full applicable period and no breach.
Otherwise return Inconclusive.

## 4. Signed policy and Home binding

### Required common policy gate

The approved mission policy must be verified in **all B0--B3 variants**,
independently of the experimental flight-evidence integrity switch. At
minimum, verify:

-   detached Ed25519 signature against the pinned/trusted public key;
-   SHA-256 policy digest over the agreed canonical JSON representation;
-   policy version and schema version;
-   mission ID and authorized run ID (`planned_run_ids`);
-   approval role, approval time, and effective validity period;
-   all mission-rule values, units, timezone, and Home reference.

An untrusted, mismatched, expired, or unauthorized policy blocks
conclusive policy-dependent decisions in every variant. B1's integrity
switch is for flight-evidence integrity, not permission to bypass policy
verification in B0.

### Home binding proposal --- approval required

The current v0.3 mission-rules schema permits a geofence center of
`"home"` or literal latitude/longitude coordinates, but does not define
a complete authenticated Home record or its binding to the arming event.

Proposed freeze requirement: 1. Bind the approved Home coordinates and
altitude reference into the signed mission-policy object (or a
separately signed, policy-hash-bound Home record). 2. Bind the runtime
arming/Home-position evidence to the same mission and run. 3. Verify its
provenance and compare the runtime Home position with the approved Home
using a documented, calibrated horizontal/vertical tolerance. 4. Never
silently substitute runtime Home coordinates when policy/Home
verification fails. 5. If the approved Home, runtime Home event,
signature, binding, or comparison tolerance cannot be verified, mark
Home-dependent evidence `Unknown`/ineligible and return Inconclusive for
affected altitude/geofence decisions.

**Open freeze item:** MQ/FZ must approve the exact Home representation,
source message/record, signing/binding method, and numeric Home-match
tolerance. The existing v0.3 schema and current C7 engine do not yet
implement this complete verification.

## 5. B0--B3 gate matrix

The A4 Rev7 core ablation keeps the signed-policy check and rule
evaluator enabled in every arm. Remote-receipt eligibility is OFF in all
four core arms; continuous remote anchoring is evaluated separately as
the P/A comparison.

  -------------------------------------------------------------------------------------
  Gate                    B0 Rule-only               B1               B2        B3 Full
                                         Integrity-only   Cross-log-only 
  --------------------- -------------- ---------------- ---------------- --------------
  Signed mission-policy             ON               ON               ON             ON
  verification                                                           

  Mission-rule                      ON               ON               ON             ON
  evaluator                                                              

  Flight-evidence                  OFF               ON              OFF             ON
  integrity / signed                                                     
  manifest                                                               

  Cross-log consistency            OFF              OFF               ON             ON

  Collection-time gate             OFF              OFF              OFF             ON

  Temporal-coverage                OFF              OFF              OFF             ON
  gate                                                                   

  Measurement-quality              OFF              OFF              OFF             ON
  gate                                                                   

  Remote-receipt                   OFF              OFF              OFF            OFF
  eligibility in core                                                    
  B0--B3                                                                 
  -------------------------------------------------------------------------------------

### Variant semantics

-   **B0:** Rules-only internal three-rule comparator. It may issue C/V
    only when rule data suffice; insufficient rule data must be recorded
    as internal Inconclusive. The external A3 single-log checker remains
    unchanged; unsupported operating-time capability is `N/A`, not a
    failed detection.
-   **B1:** Adds signed-manifest/file integrity. Rejected or unverified
    required evidence cannot support a conclusive result.
-   **B2:** Adds cross-source comparison on valid aligned overlaps and
    comparable units/references. Missing required comparison evidence or
    unresolved material discrepancy gives Inconclusive. Agreement does
    not authenticate either source.
-   **B3:** Adds all five scoped trust dimensions. Use per-source
    Satisfied/Failed/Unknown states and pair/measurement-scoped source
    consistency. Retain valid alternative evidence.

### Mission aggregation

Apply the same predeclared aggregation in all variants: - Any rule is
Violation → mission Violation. - All three rules are Compliant → mission
Compliant. - Every other combination → mission Inconclusive.

Retain all three per-rule outcomes, reasons, and evidence references. A
security finding alone must never be converted into a mission Violation.

**Current implementation note:** C7 commit `9a3918e` contains the four
variant identifiers, required-state mapping, measurement-specific
source-consistency lookup, and C/V/I aggregation. The code still
declares `draft_configuration=True`; B0 disables flight-evidence trust
gates but still requires basic source IDs and evidence references as
inputs. It consumes normalized observations
and does not verify policy signatures, authenticate Home, ingest raw
BIN/TLOG, or establish independent capture time. Therefore the matrix is
a design/configuration proposal, not proof that all gates are
integrated.

## 6. Threshold candidates from A4 Rev7

The following are **development-calibration candidates**, not final
validated values. Calibrate on development fixtures only, document false
positives/misses, and freeze the selected values and profile hash before
opening held-out labels.

  -------------------------------------------------------------------------
  Threshold                Rev7 starting Evidence/source   Freeze treatment
                               candidate                   
  ---------------- --------------------- ----------------- ----------------
  C5 maximum                     0.750 s Three periods at  Calibrate on
  position gap                           4 Hz              development data

  C5 maximum                       3.0 s A4-11-MJ          Calibrate;
  GPS/EKF status                                           missing required
  age                                                      field = Unknown

  C5 moving 3D GPS  `fix_type` 3--6 or 8 A4-11-MJ /        Confirm
  fix                                    MAVLink           supported fix
                                                           semantics

  C6 BIN/TLOG                     150 ms A4-03-FZ; A3      Calibrate; this
  alignment                              observed maximum  is alignment
  tolerance                              39.1 ms           tolerance, not
                                                           UTC clock
                                                           accuracy

  C6 altitude                        3 m A2 §9, untested   Calibrate
  discrepancy                                              

  C6 position                        5 m A2 §9, untested   Calibrate
  discrepancy                                              

  Position-jump    1.5 × mission maximum A2 §9, untested   Calibrate; units
  plausibility                     speed                   and speed source
                                                           must match

  GPS--BARO         10 m sustained for 3 A2 §9, untested   Calibrate;
  altitude                             s                   comparable
  difference                                               reference/sign
                                                           required

  EKF variance            \> 0.8 for 1 s A2 §9 / ArduPilot Calibrate;
                                         failsafe          required EKF
                                         reference         fields absent =
                                                           Unknown

  Late checkpoint    checkpoint period + E28 calibration   Determine from
                                   grace                   E28; remote
                                                           receipt remains
                                                           outside core
                                                           B0--B3
  -------------------------------------------------------------------------

Vertical-rate and acceleration limits are not specified numerically in
Rev7 and remain open. Do not invent values or tune them on held-out
cases.

## 7. Capture-time source, UTC mapping, uncertainty, and receipts

### Proposed A5 reference

Use an independently monitored, NTP-synchronized test-host clock as the
A5 real-clock reference, subject to FZ approval. Record: - clock
source/daemon and synchronization status; - UTC capture timestamp in RFC
3339 format ending in `Z`; - measured clock offset and
uncertainty/dispersion at capture; - arm/disarm event identity and
monotonic sequence; - mapping from UTC to `Asia/Riyadh` using the IANA
timezone database; - clock metadata and its evidence reference in the
run record.

The time rule is evaluated at minute precision, but minute precision is
not itself a clock-accuracy guarantee. A4 recorded an approximately 1.6
s SITL `SYSTEM_TIME` offset in a probe; boot-relative alignment alone
does not prove real-world UTC accuracy.

### Required safeguards

-   Do not use receipt time, checkpoint creation time, manifest signing
    time, or file hashing time as capture time.
-   A valid signed receipt bounds the existence/receipt of a checkpoint;
    it does not establish when the underlying data was captured.
-   Receipt chaining is limited to checkpoint creation/receipt ordering
    and existence claims. It does not prove original capture time or
    byte integrity without re-hashing against an authenticated
    reference.
-   If independent capture-time evidence or its uncertainty is missing,
    collection-time status is `Unknown`.
-   If the uncertainty interval overlaps the 18:00 or 21:00 boundary, do
    not force C or V; return Inconclusive unless another eligible
    independent time source resolves it.

**Open freeze items for FZ/MQ:** authoritative NTP source, permitted
synchronization state, maximum clock uncertainty/offset, time-source
failure behavior, and event-time tolerance. No numeric clock uncertainty
limit is frozen in the reviewed Rev7 material. Do not reuse the 150 ms
BIN/TLOG alignment tolerance for this purpose.

## 8. Coverage, conflict, and acceptance thresholds

Rev7 proposes deriving quantitative coverage thresholds from predeclared
evidence-sufficient development groups: - proposed minimum
supported-coverage floor = minimum supported coverage across those
groups; - proposed maximum B0-to-B3 paired coverage loss = maximum
observed paired loss across those groups; - if there is no adequate
development group or the derived floor is zero, make no
acceptable-coverage claim.

The actual numeric floor and loss limit must be computed from the
development ledger and approved before held-out testing. They are not
available as fixed numbers in the current schema or reviewed material.

Proposed acceptance conditions, subject to team approval: 1. Target
`U = 0` on defined full-design B3 cases; claim a reduction only where B0
has `U > 0`. 2. All prelabelled reliable/evidence-sufficient controls
receive correct, supported decisions; all-Inconclusive is not success.
3. No false Compliant where required integrity or consistency failed. 4.
Detect each deliberate modification, deletion, and reordering in the
applicable E23--E27 cases, with no false tamper alarm on clean E22. 5.
Unsigned/invalid MAVLink messages are never used as trusted evidence. 6.
E21 semantic agreement on a second machine. 7. Report M3--M7 and
supported coverage together, with raw counts and denominators; separate
D, NA, and E. 8. Retain all failures and deviations. Stop at the frozen
schedule; never stop early because results look favorable.

Timing: ten processing-time attempts per eligible input/variant; failed
attempts remain recorded. Pause on input-hash changes, configuration
drift, or missing evaluator labels.

CPU, memory, storage, network, recovery, and numeric grace limits remain
subject to team approval.

## 9. A5 pilot scope and label isolation

The Rev7 A5 core pilot is proposed as: - six new parent flights: two
normal, two altitude-breach, one geofence-breach, one time-breach; -
four derived bundles: coverage loss, missing integrity reference,
material discrepancy, negative signature; - ten cases total, 40 B0--B3
case executions, up to 30 rule instances per variant / 120 total.

Derived bundles remain linked to their parent flights and are not
counted as independent flights. TC1--TC5/A3 fixtures are development
evidence, not held-out A5 results.

Freeze case IDs, parent IDs, rule truth, anomaly labels, and
evidence-sufficiency labels with the evaluator before execution. Keep
evaluator labels in a separate sealed sidecar. The decision
engine/operator must not read these labels before raw outputs, reasons,
and evidence references have been captured and sealed.

E22--E31 anchoring/security tests are tracked separately from core
E01--E11 and M1--M8 denominators. A5 pilots E22--E24/E26/E28 on
H01--H04; P/A anchoring comparison remains separate from B0--B3.

## 10. Implementation and validation checklist

  -------------------------------------------------------------------------------
  Item                       Current evidence        A5-03 status
  -------------------------- ----------------------- ----------------------------
  120 m altitude / 150 m     A4-08 rule contract and Specified; team freeze
  geofence / 18:00--21:00    v0.3 policy schema      pending
  policy values                                      

  Time boundaries           A5-02 regression fix       18:00 inclusive;
                                                        21:00 exclusive

  Five trust dimensions and  v0.3 trust-state schema Specified
  Satisfied/Failed/Unknown                           

  Rule/measurement-scoped    Current C7 maps         Partially implemented and
  trust                      altitude→altitude,      regression-tested
                             geofence→position,      
                             time→time; source       
                             consistency lookup      
                             filters measurement     

  B0--B3 required-state      Current C7 constants    Draft mapping present; exact
  mapping                                            switches need approval

  C/V/I aggregation          Current C7 and tests    Implemented; aggregation
                                                     identifier remains draft

  Signed policy verification Not performed by        Open
  in all variants            current C7 engine       implementation/integration

  Authenticated Home binding Not represented         Open
  and tamper fixture         completely in v0.3      
                             schema/current engine   

  Independent capture-time   Current engine does not Open
  validation                 establish it            

  C5/C6 calibration and      Rev7 starting           Development calibration
  threshold profile          candidates only         required

  Coverage floor /           Must be derived from    Numeric values pending
  paired-loss threshold      development ledger      

  Held-out label isolation   Required by protocol    Must be enforced in
                                                     evaluation workflow
  -------------------------------------------------------------------------------

**Additional C7 regression evidence:**

Commit `7168d51` (`Fix C7 operating time window evaluation`) corrected
regular and overnight operating-window evaluation, including the
start-inclusive and end-exclusive boundary behavior. Three regression
tests were added for the previously failing cases. The recorded full
regression suite passed all 49 tests (49 passed), including the new
operating-time tests. This supports the A5 18:00--21:00 window semantics;
it does not by itself establish capture-time trust or freeze the
proposed thresholds.

## 11. Required approvals before status can be changed to Frozen

  -----------------------------------------------------------------------
  Decision                Required reviewer(s)    Status
  ----------------------- ----------------------- -----------------------
  B0--B3 exact switches   MQ, AH, FZ; coordinate  Pending
  and missing-evidence    SA where security gates 
  semantics               apply                   

  Signed Home             MQ, FZ, AH              Pending
  representation, source,                         
  binding, and match                              
  tolerance                                       

  NTP source, UTC         FZ, MQ, AH              Pending
  mapping, uncertainty                            
  limit, failure behavior                         

  Calibration values and  MQ, MJ, FZ, AH          Pending
  coverage/conflict                               
  thresholds                                      

  Final profile hash,     MQ, AH, FZ, MJ          Pending
  code/environment                                
  freeze, held-out label                          
  custody                                         
  -----------------------------------------------------------------------

**Freeze rule:** Once the team approves the open items, write the
approved values into the versioned policy/threshold-profile files,
compute and record their SHA-256 digests, record approval and freeze
timestamps, and do not change them after held-out evaluation begins. Any
change requires a new profile/version and must be reported as a
deviation.

## 12. Conclusion

A5-03's rule limits, evidence-eligibility semantics, proposed B0--B3
matrix, calibration candidates, time-handling safeguards, and acceptance
procedure are now consolidated into a reviewable freeze package.

This is **not yet an approved freeze**. Numeric calibration, signed
Home, clock uncertainty, coverage thresholds, and exact variant switches
require the listed team approvals. The current C7 engine has 46 passing
tests, but those tests do not establish completion of policy-signature
verification, authenticated Home validation, independent capture-time
validation, raw-log ingestion, or the full A5 experiment.
