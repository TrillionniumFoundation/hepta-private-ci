# Capacity admission and post-execution error review

This source-level argument accompanies the independent semantic candidate. It
does not claim that its Rust tests or the branch's original CI have passed.

## Constructible output states

For a declared mask selecting n fields, the shortest compact JSON object has
length

`2 + max(n - 1, 0) + sum(name_bytes + minimum_bytes + 5)`.

Two bytes are braces. Each selected pair needs two quotes around its ASCII
name, a colon, two quotes around its string value, and the minimum content.
The names are restricted to ASCII letters/digits/underscore. Repeating a
non-whitespace ASCII character realizes every positive content minimum, within
the already checked maximum. Hence this is both a lower bound and a
constructible witness, including two bytes for the zero mask. Every declared
mask is checked against maximum_output_bytes.

## Prompt-capacity bound

Let R(t,s,a,v,p) be the shared renderer's byte length for the actual task t,
session, fields/profile binding, state s, action a, version v and previous raw
output string p. Admission enumerates every real state/action pair and requires

`R(t,s,a,u64::MAX,"") + 2 * maximum_output_bytes <= 32768`.

The task and all fixed fields are actually JSON serialized, so arbitrary task
or instruction escaping is counted rather than estimated. A real version has
no more decimal digits than u64::MAX. Session identity is the actual supplied
identity; state and action are the actual declared indices/instructions.

For a valid raw JSON byte sequence p, the default string serializer adds at
most one escape byte per original byte, excluding the surrounding quotes that
are already present for the empty previous string. The only raw ASCII control
bytes allowed in valid JSON are tab, carriage return and line feed outside
strings; these use two-byte escapes when embedded. Controls inside a JSON
string have already been escaped in the raw sequence. Quotes/backslashes also
expand by one byte. Other ASCII and UTF-8 bytes are copied by the default
renderer. Therefore `R(...,p) - R(...,"") <= 2 * len(p)`.

The locked serde_json version is 1.0.157. Its actual default string escape table
and writer were inspected in the primary source:
https://github.com/serde-rs/json/blob/v1.0.157/src/ser.rs
(Git blob 053f95a29080e58316d7d52011f97fe02424387f). The boundary and
whitespace/control/Unicode tests exercise this premise; no external serializer
or alternate escaping implementation is used in admission.

The initial previous string is empty. A later previous string is used only
after the actual native output passed JSON parsing and its declared raw byte
limit. Thus every later rendered prompt fits the native byte bound. Actual
prompt construction still checks its length. A declared output limit of 16 KiB
is conservatively rejected because its doubled reserve leaves no room for the
envelope. This is intentional conservative admission, not an estimate of the
typical response length.

## Every remaining question-mark propagation

The native generation implementation has these fallible operations:

| Operation | Why it cannot discard an already executed prefix after admission |
| --- | --- |
| Prompt-capacity admission | Occurs before execution-owner construction, any modeled charge, native reservation or dispatch |
| Execution owner construction | Numerical validity, work bounds and initial feasibility are checked before the first attempt |
| `plan(snapshot)` in the loop | The owner is local and is Ready at each loop entry. Initial feasibility was checked by construction. A selected refinement's positive-support successors all have feasible continuations in the finite solver. Successful observation chooses one such successor and preserves the reduced budget/horizon. The exact current snapshot is passed |
| `profile.prompt` | The same immutable profile generated the model, so the selected state/action exists. Its renderer is shared with the all-action capacity check above. Only a previously accepted bounded JSON output can reach a later iteration |
| `begin(decision.before)` | No await or owner mutation occurs between plan and begin. It repeats the same query on the same local owner snapshot; exact costs and action identity are unchanged |
| `stop` after native Err | Begin installed the pending decision. The native call only receives the separate durable owner; it cannot mutate this finite owner. The exact decision version is supplied |
| `stop` after feedback error | Projection errors occur before owner mutation. Refinement/emission checks return errors before changing pending state. The sole branches clearing pending state return successful feedback, so they do not enter this stop path |

Finite horizon is at most 32, so at most 33 begun versions occur and version
increment cannot overflow. Each continued refinement decreases horizon and
budget according to an already feasible solver action. Loop exits occur only
after a successful stop or sealed emission; the final nonterminal-phase error
is consequently unreachable under these local invariants.

The actual native call's errors are always handled into a report with the
attempt's fixed identity and modeled charge. Available native observations are
retained; unavailable observations remain absent. None of these arguments
reclassifies unknown physical usage as zero or authenticates a validator using
a digest.

## CLI delivery and unavoidable process failures

Profile/task admission can return the ordinary CLI error before any attempt;
there is no fabricated empty execution report. Once run_generation returns a
report, its JSON representation contains derived structs, strings, integers,
options and finite modeled values, without fallible custom serialization or
non-string map keys. A failed execution report is printed before the CLI's
unsuccessful exit. The new capacity-error snapshot checks the ordinary
pre-admission error path.

Process crashes, allocation failure or a closed stdout can still prevent report
delivery. Physical observations already committed by the native driver remain
recoverable from the journal. This review makes no guaranteed-delivery claim.

## Planned validation

The candidate retains the three minimum-JSON tests. Two new profile tests
cover the exact conservative boundary with a longer later action, escaped task,
actual session/maximal version width, and accepted JSON with raw whitespace,
escaped controls and Unicode. The real Agentd/App Server test adds the 24 KiB
task / 16 KiB output-limit counterexample before its successful calls, requiring
zero provider requests and unchanged journal bytes. The actual CLI process
test adds the same admission failure and an inline stderr snapshot. All these
tests still require native execution on the semantic candidate.
