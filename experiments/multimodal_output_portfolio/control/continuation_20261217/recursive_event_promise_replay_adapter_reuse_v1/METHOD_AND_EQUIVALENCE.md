# Saved replay adapter reuse: equivalence and bounds

Status: prepared source only. No source import, AST, compiler, replay, model, solver, entropy, exp/log or remote operation was executed for this revision.

## 1. Exact scope

The preceding prepared-reuse v1 is immutable. Its actual normal exit was 2, with CPU 35.006148256 s and wall 35.463607672 s. Two hidden catalogues and one 22-column replay bulk were published. Although 43 replays returned and 5,461 events were counted, only 22 returned columns / 2,794 events were in a completed replay bulk; the other 21 returns are not a fully published result. The CPU work guard, rather than the 45 s wall limit, was reached. No per-phase CPU evidence existed in that run.

This revision changes only promise_event_replay.py and promise_saved_driver.py. The six dependency identities in INPUT are explicit; compiler C and controller D, base adapter A, monitor M and recursive evaluator R retain their exact original bytes. All 25 original data files are unchanged. It uses a new output directory and no preceding partial scientific output as input.

## 2. The repeated deterministic work

Each old replay creates M.EpisodePolicyAdapter, which constructs A.EpisodePolicyAdapter, which parses the 1,576,511-byte actual controller and constructs D.EpisodeController. D serializes and reparses that same plan, removes controller_id in its private parsed copy and verifies the canonical body hash. Its constructors bind fixed table data only; no episode state is created there.

The full 88-replay menu previously constructed this chain 88 times. The new driver constructs it exactly once for each of 2 visibilities × 2 probability modes × 2 domains: 8 bindings. The separate two A constructors inside the one C dataset preparation remain. Total A constructions on the complete path therefore change from 90 to 10.

The 80 removed replay constructors eliminate 252,241,760 bytes of complete-plan JSON parsing, 252,235,120 bytes of complete-plan canonicalization and 43,520 duplicate-key checks. These are deterministic source/data volume counts, not runtime measurements. Sixteen new before/after snapshots serialize 37,801,800 bytes of full plan plus the domain controller roots. Hashing, table equality comparisons and timing have a cost too. No speedup or completion time is asserted.

## 3. Binding and ownership

PreparedReplayAdapter is a frozen binding. Its key contains the complete C preparation identity, visibility, catalogue identity, domain, probability mode and the all-A catalogue identity or null. C's preparation identity binds every original input and all nine carrier/source identities. Reuse also requires the identical immutable plan_raw bytes object and the same catalogue objects. The graph-to-domain dispatch map comes from C's already validated immutable Column.input_identity and PreparedFamily.domain; each graph is still independently pinned and parsed by the original replay entry before its adapter is selected.

The frozen wrapper does not make the nested legacy Python dictionaries deeply immutable. The justification is narrower and explicit: all pinned A/D/M episode consumers read those tables, and a complete fixed-table snapshot is compared before and after each 22-column batch. The snapshot covers the full A plan, D's separate domain-roots copy, controller/adapter owner and domain, execution/probability modes, and catalogue identities. It also checks the expected object aliases. Snapshot checks do not replace any original event check.

## 4. Read-only call chain and fresh state

D.begin reads one row and returns a new native dictionary. D.act reads fixed observations/counts and modifies only nxt=dict(state). A.native creates a dictionary from a frozen native tuple. A.begin creates a fresh frozen EpisodeState; A.act, observe and observe_terminal use dataclasses.replace and fresh local lists/tuples. A.metadata returns a new dictionary. No A/D episode method assigns to its persistent plan, roots or adapter fields.

M.begin/act/branch/observe/observe_terminal call these original A methods and construct fresh frozen PromiseState objects. M._checked and _bind only read catalogue/fixed tables; M.public_view and metadata create new output dictionaries. The original complete public whitelist, unknown-error-rate interval semantics and private-J separation remain unchanged. Global check counters and shared time guards are diagnostic/resource state; they do not select counts, promises or actions.

Every replay still parses and verifies its own graph, creates fresh outputs/nodes/parent maps, calls a fresh adapter.begin, and initializes states={0:state} and records=[]. The entire original body from payload decoding through 127 events and the return value is byte-for-byte unchanged. No episode state, private J, record list, source outcome or branch state is stored in the cache. Thus for a completed call under the same fixed input/catalogue, the output record is equal to the original constructor-per-column execution. The resource-abort prefix may differ and remains a partial result.

## 5. Scientific and publication invariants

The menu remains 4 catalogues, 88 complete graph replays, 11,176 events and 8 gzip bulk outputs. All public alias comparisons, unknown-rate guards, original physical promise equations, original net-Q32 fee convention, original 32 floors and all recursive evaluations remain in the original functions. The 88 complete graph JSON parses (182,153,808 raw bytes across the menu) are not removed.

The complete path additionally requires 8 constructor returns and 8 unchanged-table afterchecks. A failed constructor or replay preserves only already returned/verified counters and complete published bulk files; no missing output is filled. Full success still needs exit 0, the exact 20-file namespace, the complete manifest and the final stdout namespace confirmation. A lone complete-looking receipt does not establish this.

Family/catalogue IDs and scientific bulk schemas do not include driver counters or the preparation provenance identity. Therefore equal original bytes and these unchanged semantic functions imply equal scientific catalogue/replay bytes on completion. The four original hidden gzip members are predeclared byte-comparison targets; this new version has not yet established the comparison. Source originals, provenance, counters, timing and RESULT/RECEIPT are deliberately different.

## 6. Timing and unchanged budget

Eight fixed sequential phase labels account dataset preparation, catalogue compilation/serialization, adapter preparation, column replay, adapter afterchecks, public bundle validation and bulk publication. Failed calls contribute elapsed time in finally. Nested expression arguments are evaluated before the outer timer begins, so these timed phases do not overlap. Admission, small checks, timing overhead and final publication are not exhaustively represented by their sum.

The same single source-start clock governs all work and publication. Work remains 35 CPU / 45 wall seconds; publication has 39 CPU / 54 wall seconds from that same start. RLIMIT_CPU 40/41, self alarm 58, AS 1 GiB, FSIZE 4 MiB, NOFILE 48, CORE 0, one-CPU affinity, nice at least 15 and 28 MiB cumulative physical output are unchanged. No cgroup, cloud execution, additional process or external watchdog is claimed. Exceeding any original cap still yields an honest partial result, never an automatic retry.
