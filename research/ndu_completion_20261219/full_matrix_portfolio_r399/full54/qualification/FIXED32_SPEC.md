# Full-coordinate confidence fixed32 — source-only finite qualification specification

Status: SOURCE_ONLY. No AST, import, candidate, reference, owner, H, model or provider execution has occurred. This is a new menu; the earlier grid149, full133 and all earlier actual qualifications are unchanged and are not replayed.

## 1. Frozen scientific inputs and new entry

Runtime dependency order is joint_moment_state, grid_confidence, full_grid_confidence, full_grid_reference, qualify_full_grid. The first three modules are unchanged:
- joint_moment_state.py: 11423 bytes / SHA256 1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db.
- grid_confidence.py: 8172 bytes / SHA256 a15c11a67fe77fbb640611f625fe6c1ca72f04ccb7b62319abdaedda1a93c411.
- full_grid_confidence.py V2: 11852 bytes / SHA256 3569f95b10741c5c3d1c46beca31c39102aeffec55a6a6a0fb810224905271e5.

The sole numerical entry is qualify_full_grid.qualify(report), where report is a caller-owned fresh exact dict. Two new modules define the fixed menu and independent arithmetic references. They perform no filesystem, network, model, H or provider operations. The original Work remains at 256 result bits and 8192 checked arithmetic operations per object. No old admission gate is bypassed or weakened.

The planned complete menu has 32 public invocations: 13 normal returns and 19 exact ValueError refusals. Public kinds are grid 7, apply 12 and bound 13. Actual entry and return counters differ on refusals. Unexpected exception type, message, return or reference mismatch fails the whole qualification, retaining the prefix; nothing is retried or silently omitted.

## 2. Coordinate convention and numerical scope

For dimension d the order is m_i, A_ij in lexicographic i<=j order, b_i, c0, d0. There are d+d(d+1)/2+d+2 entries, at most 54. The caps are Gamma_i, Gamma_i*Gamma_j, Gamma_i*Cmax, Cmax, Cmax^2. A zero cap contributes no probability-budget coordinate.

The new wrapper uses the unchanged scalar grid with one-coordinate alpha=alpha/p and child positive_coordinates=1. Every returned child allocation is checked against
alpha/[epoch*(epoch+1)*K*p*(j+1)*(j+2)].
This is an explicit new 54-coordinate composition, not a claim that the old scalar API's 26-coordinate gate now admits p=54 directly.

All runtime results remain conditional arithmetic. No fixed statistical target, sampling or deployment bias assumption, latent-result filtration, physical receipt interval, joint-law witness, paid cost, physical generator, policy activation or global optimum is admitted by this menu.

## 3. Thirteen normal public calls

Let R=5/512; z=0; o=1. All displayed numbers are exact Fraction inputs.

P01: full_grid_radius(1/10, epoch=1, K=1, p=54, n=65536, J=20).
Expected selected index 5, normalized radius R, and one-coordinate finite-grid budget 7/7920. Across all 54 coordinates in this epoch/key the budget is 21/440, below alpha/2. Each of the 21 integer q witnesses is independently checked for sufficiency and minimality.

P02: apply_full_radius for d=8, Gamma_i=1, total Gamma=4, Cmax=1, and all 54 unresolved widths, sampling biases and deployment biases zero, using P01. All 54 caps are 1 and all radii/errors are R.

P03: full_error_bound on P02, v box [-1,0], beta=1/10.
The common payoff box is [-5,0], with diameter 5 and center -5/2. Hand expectations:
mean error=9R, centered second error=126R, variance error=171R,
risk-function error=351R/20=351/2048.
The numerical monotonicity condition beta*D=1/2 is true, while all physical/statistical admission flags remain false.

P04: same application as P02, but every unresolved width=1/16, sampling bias=1/64 and deployment bias=1/32. Every error is 61/512. This specifically checks that both biases are added and that an unresolved numeric width does not settle an actual cost.

P05: bound P04 under P03's support, value box and beta. The coefficients are again 9,126,171,351/20 times 61/512.

P06: full_grid_radius(1/4,1,1,5,64,0). One point, q=6, normalized radius 7/32, allocated budget 1/80.

P07: d=3, components (1,0,1/2), total Gamma=1, Cmax=0. In the defined 14-coordinate order the caps are
(1,0,1/2, 1,0,1/2,0,0,1/4, 0,0,0, 0,0).
There are five positive and nine zero coordinates. Set widths=cap/8, sampling=cap/16, deployment=cap/32 and use P06. The radius is cap*7/32 and the error cap*7/16; zero-support coordinates remain exactly zero.

P08: conditional error bound with d=3, all component/total/fee support zero, all 14 errors zero, v box [-1,0], beta=1. All six DifferenceBound fields are zero. This does not invent a p=1 grid for a p=0 family.

P09: d=2, components (1,1), total Gamma=1, Cmax=1, box [-1,0], beta=1/2. Of the nine errors only A01 (index 3) is 1/8. Mean error=0, centered second=variance=1/4, risk error=1/16. The beta*D=1 boundary is included. Omitting the off-diagonal factor two would incorrectly halve this result.

P10: same supports/box/beta as P09, with errors 1/8 only at indices 0,6,7,8 (m0,b1,c0,d0). Expected mean=1/4, centered second=7/8, variance=11/8, risk error=19/32. This isolates the centered first-moment and cost contributions.

P11: same input as P09 but beta=1. The arithmetic returns risk error 1/8 and numerical monotonicity=false since beta*D=2. Error propagation is not mislabeled Bellman admission.

P12: full_grid_radius(1/10,1,1,54,1,0). q=9; normalized radius is clipped to 1.

P13: d8 supports from P02, P12 radius, and all widths/sampling/deployment components equal 1. Each unclipped error is 4, while each returned radius/error is exactly 1.

One separate deterministic two-action reference uses E=P03.risk error, true values (-1-E,-1+E), equal anchor values (-1,-1) and lowest-index tie selection. Both values are in [-5,0], each anchor error is E, and actual selection loss is 2E=351/1024>E. This is a conditional error-transport example, not an observed physical portfolio or an extra public candidate call.

## 4. Nineteen refusals, preserved inputs and prefixes

Each refusal accepts only exact type ValueError and the exact stated message. The public call record and candidate journal are retained before any assertion.

N01/N02: grid p=0/p=55; "full positive coordinate count bound". ADMISSION phase and empty child journal.
N03: float alpha=0.5; "exact Fraction required". The original input is retained as type/repr, never encoded as an accepted rational.
N04: grid alpha=54/2^65, epoch=K=n=1,p=54,J=1; "exponential integer loop bound". After division by p, the first allocation is 2^-67 and q=48 is the first sufficient exponent; its normalized bound is 385/8. The second allocation is 1/(12*2^65); q=48 remains insufficient. The child preserves its first complete point, integer_iterations=96, checked_operations=11, and the second point's allocation, exponent=48 and exact left/right integers. The outer operation count is 1 and phase ONE_COORDINATE_GRID. The independent reference does not compute or admit q=49.

N05: application width vector length53; "full error vector dimension". All54 caps, current_vector=unresolved, current_coordinate=None remain.
N06: first unresolved width3/2 with cap1; "full pending width outside support", unresolved coordinate0.
N07/N08: sampling/deployment vector last coordinate=-1; "negative full coordinate error component", exact vector and coordinate53 remain.
N09: pass the scalar GridRadius object instead of FullGridRadius; "exact FullGridRadius required", before any radius recheck.
N10: p5 mixed support with P01's p54 radius; "full positive coordinate family mismatch", before recheck.
N11: alter only P01's child normalized_radius to R+1/1024; "full radius object does not match exact construction". The canonical recheck completes and its prepared_result and complete allocation journal are retained and independently checked.
N12: d8, P12 radius, widths/deployment zero, sampling zero except last value 2^256-1. The valid 256-bit input is accepted, but adding radius1 yields a 257-bit result: "fraction bit bound". Preserve 53 complete radii/errors, current index53 with radius1 and unclipped_error=None, phase ERROR_SUM, own checked_operations=261, maximum_fraction_bits=257 and failing add operands. The completed radius recheck remains separately inspectable.

N13: bound with d1 component 1/D, D=2^255-19, total Gamma1,Cmax0 and zero errors. The A00 cap product refuses: "fraction bit bound". Preserve accepted support, the first cap1/D, current A00, one checked operation, maximum_fraction_bits=510 and both multiplication operands.
N14: bound error vector length53; "full error vector dimension". The completed54 caps remain, phase CAPS, current_cap=None, and ERROR_INPUTS has not started.
N15: bound first error3/2 with cap1; "full coordinate error outside support", error index0.
N16: value box supplied as a list; "full two endpoint value box required", after error index53.
N17: beta=-1; "full value box or beta outside fixed bounds", after error index53.
N18: first error is float0.5; "exact Fraction required", error index0, original type/repr retained.
N19: d9 component tuple; "full component dimension bound", phase SUPPORT and empty accepted-support prefix.

N13 intentionally demonstrates a result-bit refusal; it is not a test of zero temporary allocation. N12 intentionally preserves the computed-radius prefix instead of clamping away an overflowing exact sum.

## 5. Independent references and counts

The independent helper imports only Fraction. It never calls the candidate, its Work, its cap helper or its grid routine.

For each returned grid point, the helper independently computes integer powers and checks
2*den(allocation)*24^q <= num(allocation)*65^q
and the reverse strict inequality at q-1. It reconstructs the rational point bound, selected index, clipped radius and allocated finite-family budget. Returned and nested grids are not accepted merely because their candidate journals say COMPLETE.

The error-box reference independently forms all coordinate caps and each radius+width+sampling+deployment sum. The bound reference expands the upper triangle into a full symmetric matrix and uses all ordered matrix entries. Its risk-error check also uses a linear coefficient expansion separate from the candidate's sequential variance-error formula.

The complete menu contains 21 reference invocations:
- 9 complete-grid references, 89 complete points: four J20 grids and five J0 grids.
- 1 partial-grid reference, 2 inspected points (one completed and one rejected at q48).
- 4 full error-box references.
- 6 full uniform-bound references.
- 1 two-error selection reference.

The same retained journals contain 48 Work objects: 32 public plus six completed application rechecks plus ten scalar child objects. Their statuses are 28 COMPLETE and20 REFUSED. These are counts of the explicitly retained Work journals on the complete fixed menu. They are not a claim that a missing nested journal proves no invocation on an unexpected interrupted path.

Complete fixed checked-operation accounting:
- 13 full-grid Work objects: 4*47+5*7+1 =224.
- 10 scalar-grid Work objects: 4*110+5*10+11 =501.
- 12 application Work objects: 3*261+66 +5*45+10+45+261 =1390.
- 13 bound Work objects: 2*164+54+3*41 +1+5*45 =731.
Total: 2846. Individual original 8192-operation limits remain unchanged.

Integer-loop work is at most 89*48+96=4368 iterations. Independent powers use exponents at most48; no logarithm, exponential, square root, isqrt or H evaluation is called. The independent reference's ordinary Fraction operations are not added to the candidate Work counter or mistaken for a CPU-time guarantee.

## 6. Retention and entry result

The caller-owned report receives each input and empty journal before public entry, every raw returned dataclass before checks, and every exact exception before checks. Each reference row is appended before its work, including the current coordinate/point. The failing public/child Work prefixes remain in the returned or failed report.

At completion the recursive plain conversion preserves Fraction objects for the physical owner's exact hexadecimal rational wire; dataclasses become explicit type/field mappings. Floats in refusal inputs retain type/repr and accepted_numeric_value=false. A serialization failure is secondary to an existing first error; it cannot silently replace that first error. This does not promise successful persistence after arbitrary memory exhaustion: the physical owner must preserve its own original streams and failure summary.

Successful top-level keys include status=PASS, calls_entered=32, calls_returned=13, expected_refusals=19, first_error=None, current_case=None, current_reference=None, and reference_entered=reference_returned=21. h_calls, model_calls, provider_calls, hia_calls, old_qualification_replays and both isqrt counters remain0. Each nested Work effect counter/flag is independently inspected.

A source-only state is not an actual PASS. Root must review the final source pins, output budget and distinct create-only physical freeze before authorizing one run. No owner is invoked by this packet.
