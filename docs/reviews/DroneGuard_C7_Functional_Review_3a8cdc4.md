# DroneGuard V5 --- C7 Functional Review Report

**Review status:** Functional Review: PASS\
**Reference build:** `3a8cdc4733b5bb0ea5b0dccb96c1ab96736e6da5`\
**Tree:** `c7ead1db73f5437b22d3af6cb089a1636b5993de`\
**Review scope:** Functional compatibility of the integrated C7 behavior
with the documented Rev7 Core candidate requirements.

## 1. Review conclusion

The integrated C7 behavior in reference build `3a8cdc4` is accepted as
functionally compliant with the documented Rev7 Core candidate behavior,
within the scope of the supplied source code, regression tests,
integration patch, candidate specification, and freeze record.

No demonstrated C7 functional regression was identified in the supplied
integration patch and targeted tests. No further C7 implementation
changes are required at this time.

This PASS applies to the **functional review only**. It is not formal
approval of the complete evaluation protocol, nor independent
reproduction of the full 471-test suite.

## 2. Functional compatibility findings

  ------------------------------------------------------------------------
  Requirement / scenario  Reviewed behavior and    Result
                          evidence                 
  ----------------------- ------------------------ -----------------------
  Policy and              Local verification       PASS
  run-authorisation       checks custodian         
  binding                 signatures, policy and   
                          authorisation bindings,  
                          flight/mission identity, 
                          and session              
                          prerequisites.           

  Local evidence          Checkpoint signatures,   PASS
  integrity               sequential chain links,  
                          segment hashes, byte     
                          lengths, and bindings    
                          are verified.            

  Invalid or modified     Integrity-enabled        PASS
  evidence                variants exclude         
                          evidence that fails      
                          local commitment         
                          verification; targeted   
                          regression coverage is   
                          supplied.                

  MAVLink signing         B1/B3 rely on the        PASS within documented
  admission               recorder's stored        scope
                          signature-verification   
                          verdict; unsigned and    
                          invalidly signed frames  
                          are excluded in the      
                          tested scenarios.        

  Verified outside-window Tested real-time B1 and  PASS in tested
  time                    Gazebo B3 scenarios      scenarios
                          produce an               
                          operating-time violation 
                          when the applicable time 
                          reference is sufficient. 

  Invalid or inconsistent The applicable decision  PASS
  clock                   is inconclusive rather   
                          than asserting an        
                          unsupported              
                          operating-time           
                          violation.               

  Missing temporal        Real-time B3 returns     PASS, subject to
  reference               Inconclusive when a      protocol approval
                          sufficient independent   
                          time reference is        
                          unavailable.             

  Unconfirmed local       B3 does not establish    PASS
  checkpoint tail         compliance when the      
                          final local checkpoint   
                          is unconfirmed.          

  B0--B2 versus B3        B0--B2 intentionally     PASS as documented
  time-trust gate         omit B3's additional     design
                          time-trust gate as an    
                          ablation design.         
  ------------------------------------------------------------------------

## 3. B3 real-time timing limitation

For real-time B3 operating-time decisions, clock agreement alone is not
treated as an independent time reference. Where a sufficient independent
reference is unavailable, R3 is classified as **Inconclusive**.

This behavior is documented in the Rev7 Core candidate and freeze record
and has been adopted for reference build `3a8cdc4`. Formal approval of
this design decision remains part of the final evaluation protocol.
Inconclusive outcomes must remain included in evaluation results.

For Gazebo B3, the candidate uses the authorised simulation-time
reference, continuity, clock agreement, and armed-period coverage. The
tested simulation scenarios distinguish valid outside-window evidence
from inconsistent or insufficient temporal evidence.

## 4. B0--B2 ablation distinction

B0--B2 do not implement the additional time-trust gate used by B3. This
is an intentional ablation distinction, not an accidental omission. The
distinction must remain explicit in the final evaluation protocol and
interpretation of comparative results.

## 5. Documented limitations

The following limitations are recorded and are not treated as newly
identified C7 functional failures:

1.  Post-flight MAVLink admission relies on the recorder's stored
    signature-verification verdict; original wire messages are not
    independently re-verified during post-flight verification.
2.  The current design does not protect against falsification before
    local evidence commitment or compromise of the collector signing
    key.
3.  Analysis must use sealed, quiescent evidence copies; the design does
    not claim complete protection against all changes between hashing
    and parsing.
4.  Rev7 Core checkpoint receipt eligibility is OFF, while the
    pinned-server-signed session grant remains a prerequisite for
    authenticating the local checkpoint chain.

## 6. Development test evidence

The supplied freeze record reports:

-   Python regression: 471/471 PASS
-   UI: 10/10 PASS
-   Session closure: 3/3 PASS
-   Live MAVLink: 11/11 PASS
-   E28 development: PASS
-   Rev7 Core live evidence demonstration: PASS

These are reported development results from the integration package.
They were not independently re-executed as part of this functional
review and are not held-out evaluation results.

## 7. Conditions for formal evaluation approval

Formal approval of the overall assessment remains contingent upon
completion of:

-   Final evaluation protocol approval, including the B3 real-time
    timing limitation and B0--B2 ablation distinction.
-   Final schedule and case-map sealing.
-   Independent ground-truth and evidence-sufficiency sealing.
-   Evidence preservation and custody controls, including SHA-256
    manifests, separately archived fingerprints, pre-processing
    verification, and locking B0--B3 output fingerprints before
    reference data is accessed.
-   UID2 public repository-history security clearance.

The original evidence must remain unaltered, and reference data must
remain independent and confidential until evaluation outputs are
finalised.

## 8. Final status

**Functional Review: PASS**

The integrated C7 behavior is accepted for reference version `3a8cdc4`
within the defined functional review scope and stated limitations. No
further C7 modifications are required at this time.

**Formal evaluation approval: PENDING / CONDITIONAL**\
It remains contingent on completion and approval of the evaluation
protocol and all required sealing and security-clearance activities.

------------------------------------------------------------------------

**Review basis:** `A5_Integration_337032a_to_3a8cdc4.patch`,
`REV7_CORE_CANDIDATE.md`, supplied Rev7 regression and security
evidence, and `A5_Freeze_Record.txt`.\
**Review type:** Independent functional compatibility review; not a full
security certification or formal evaluation authorisation.
