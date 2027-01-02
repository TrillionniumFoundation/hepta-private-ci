# Contact-region fixed report and physical resource bound

Status: SOURCE_ONLY. No new candidate, reference formula, isqrt, owner, preparer, AST, model or remote job has run in producing this document. All counts below are static upper bounds for the fixed CONTACT_INPUTS.json, not measured execution counts.

## 1. Finite structure, including aliases

The fixed cases have at most N=7 nodes, T=5 terminal nodes, E=6 edges, A=3 action rows, K=3 atoms in a selected policy, P=3 complete reference policies, C=3 completed cells, one split, four completed bound refreshes. These maxima need not coexist; their product gives a conservative bound.

The owner's plain() recursively expands repeated objects. We count every appearance, including the same Problem in prepared_problem and journal.input; node_values in both bellman and bellman_return; selected_law and law_return; incumbent and incumbent_history; returned_result and row.result; and pending_split when it also occurs in splits. No object identity compression is assumed.

| Fraction appearances in one fixed case | Upper bound |
| --- | ---: |
| Two prepared Problem appearances: 2(T+E+5) | 32 |
| Three moment traces, including retained arithmetic: 3(N+E+2A+6) | 75 |
| Admission/global current arithmetic, input parameters, width, full contact-domain trace | 45 |
| Completed cells: C(3N+E+A+7K+59) | 330 |
| Original complete-policy reference moments and extrema: P(6K+5)+3 | 72 |
| Per-cell whole-policy reference G, error, upper, root target, J band: C(10P+5) | 105 |
| Incumbent history and current incumbent: (C+1)(4+2K) | 40 |
| Two complete return views: 2(11+2K) | 34 |
| Split plus pending-split duplicate | 32 |
| Four bound-history rows plus last_valid_bounds | 15 |
| One planned but not entered child's box | 4 |
| Total | 784 |

Rounding the total to 1024 leaves room for fixed bookkeeping. Expected refusal R_TOO_SMALL has no cells; INTERRUPTED_SPLIT has only two completed cells and the planned third. No partial reference loop, unexpected signal or external IO error is needed for these two expected refusals.

A successful candidate Fraction has at most 256-bit numerator and denominator. The independent reference imposes 1024-bit intermediate bounds. Use the larger bound uniformly: each reduced Fraction in the owner's hexadecimal wire occupies less than 600 ASCII bytes. Integers for the original 64-bit root witness are at most 386 bits and fit within a 128-byte ordinary-field allowance. The nine root references verify saved witnesses by integer multiplication, not a new root call.

Ordinary retained fields, containers and fixed raw-input text fit a separate 2048-unit allowance per case, with 128 bytes per unit: 256 units for raw case plus the two Problem encodings, 256 for the three moment traces, 128 for domain/admission state, 768 for three cell structures, 256 for reference containers, and 256 for returns/incumbents/split/bound/error metadata. The actual sum is 1920 units; 2048 is used. Fraction literal bodies are charged in the preceding bound, not counted as short ordinary values. All fixed error messages, action labels, scientific field names and fixed input integers fit this ordinary allowance.

Thus a fixed case uses at most 1024*600 + 2048*128 = 876544 bytes. Seven cases use at most 6135808 bytes. A further 1048576 bytes covers the top-level copy of CONTACT_INPUTS, checks, counts, owner before/use/after file/interpreter identities, summaries and JSON delimiters. The complete normal/declared-refusal RESULT upper bound is therefore 7184384 bytes, strictly below 8 MiB and below the unchanged 16 MiB file cap. This is a structure bound, not an observed size.

## 2. Physical admission remains unchanged

CPU soft/hard 10/15 seconds; one allowed CPU chosen by lowest affinity index; nice at least 15; address space 512 MiB; work alarm 40 seconds and total wall bound 45 seconds; FD limit 64; regular output 16 MiB per file and 64 MiB total; initial free-space floor 128 MiB. A bound is a limit, not a completion guarantee.

Owner output names remain START.json, RESULT.json, optional FAILURE.json, FINISH.json, optional EXIT_FAILURE.json. All actual bytes, including failed prefixes, consume the same 64 MiB ledger. The source/expected-menu size bound above does not make arbitrary OS exception messages or mismatching external bytes bounded by 8 MiB. Such failures use the existing exact short-write/prefix and first/secondary-error handling; a cap or failed retention is a nonzero failure, never a field deletion or PASS.

Full stdout is at most the existing 8192-byte summary on the ordinary path. The independently bounded stderr fallback is at most 8192 bytes. The root must retain the original exec request, any real session identity, full dual streams and terminal exit. No process ID/UNKNOWN receipt is treated as permission to retry.

## 3. Inputs and work counts

The runtime owns five project modules. Its frozen read set is the six runtime files including RUN_OWNER.py, CONTACT_INPUTS.json, RUN_FREEZE.json, and the actual resolved interpreter: nine before/after roles. Each of the five numerical module bytes and the input is read and checked again immediately before use. PREPARE_SOURCE_ONLY.py and DECODE_RESULT.py are preparation/data tools and not numerical imports.

The source-only preparer checks nine materialization members, of which eight are Python, then reads the actual interpreter (at most 32 MiB), parses the eight sources with ast only, and creates three <=64 KiB preparation outputs. It does not launch the candidate or create its execution root.

The scientific menu declares seven new solve calls: five returned and two exact expected refusals. It declares 21 moment Bellman returns, ten planned cells, nine entered/returned cells, nine original objective root returns, one committed split and zero old solve calls. Independent references enumerate thirteen whole-policy laws and fifteen fixed-center policy G values; they use zero new isqrt calls. The expected checked-call sequence 194,147,270,81,194,306,85 totals 1277, derived from source call sites. It is neither total CPU operations nor an actual counter receipt. Actual journal counters, resource observations and source/interpreter before/use/after pins remain authoritative.

## 4. Mathematical scope

The original support-wide admit is unchanged. The new contact R=27/25 is separate from the old Problem.lambda_upper=9/8. Only a complete covering leaf cut gives a global upper bound. A particular cell's upper need not exceed the J of the center-selected policy when its contact point lies outside that cell.

Positive tolerance has the stated ideal-arithmetic refinement argument. Tolerance zero has no general finite-termination guarantee; the two zero-tolerance fixed cases terminate because their exact gap is zero. Work or bit limits can stop any other input while retaining the last valid parent cover. No statistical law, physical cost, constrained shared-parameter policy class, or recursive H36 objective is admitted by this fixed finite-tree calculation.
