# Saved8 output and physical-resource contract

This is a source-only successor to the already executed r388 nonlinear owner.
The four numerical/interface modules and the three inputs are copied without
byte changes. No candidate, qualifier, owner, or launcher has run in this source
preparation. AST parsing is a separate static operation recorded in review/.

## Fixed work

One call to `run_saved_fixed8` consumes the eight successful cases in the fixed
1621089-byte original RESULT. The 12967-byte independent root join and the
12320-byte saved8 input contract are also exact inputs. All three are bounded
by a complete 2 MiB read, including the read whose bytes are passed into the
qualifier. Admission and final identity reads use the same complete-read gate.
The original RESULT would be rejected by the parent's old 1 MiB input gate;
this successor explicitly changes only frozen input reads to 2 MiB.

The sole entry performs 8 mappings, 8 explicit packs, 8 internal record pack
validations and 8 workload pack validations: 24 pack calls. It emits the
unexecuted workload for `ndu_gate`, with exact Python integer JSON tokens.
There are no H, risk, square-root, isqrt, old qualifier, model, provider or
native calls. The hand16 files are not materialized into the execution root.

## Full saved8 retention bound

The fixed inputs are ASCII JSON. A source-preparation read measured their
compact encodings without invoking any numerical/interface module:

| Original input | Complete bytes | Compact JSON bytes |
|---|---:|---:|
| Nonlinear actual RESULT | 1621089 | 1621088 |
| Root saved join | 12967 | 10960 |
| Saved8 contract | 12320 | 9886 |

The raw RESULT is parsed sequentially for each case; it is not inserted into
the new report and not kept as eight parsed trees. Each mapping retains only
root/profile/setup projections, the context, and the adapter packet. The
qualifier retains one root join and one input contract.

For this fixed menu the projected original fractions are below the original
1212-bit maximum; transported setup bounds are required to equal the original
saved bounds. Adapter inputs are at most 512 bits and the fixed scale is 2^61.
The recorded scaled margin therefore fits the 1212-bit allowance as well.
A signed hexadecimal component of at most 1212 bits occupies at most 307
characters. A two-component rational object is conservatively at most 680
ASCII bytes, including field names and punctuation.

The projection has at most 14 rational objects plus six bounded strings.
The adapter record has ten rational objects, three decimal u64 strings and
bounded labels. A context has thirteen strings, each capped at 160 characters.
The same output is serialized in three locations in a case (the top row,
consumer result, and mapper result); the mapper also retains one separate
projection, context and five rational objects for the returned packet. Keeping
all these repetitions, 128 KiB per complete case is a conservative allowance.
Eight cases consume at most 1 MiB. An additional 32 KiB covers the root join
and contract. The adapter bounds the workload's raw UTF-8 at 65536 bytes; as a
JSON string it uses at most 131074 bytes. A further 128 KiB covers the summary,
source/input/interpreter pins, environment and wrapper fields. The resulting
fixed-success envelope is below 1.3 MiB; the complete actual RESULT is capped
at 2 MiB by the owner.

This is not a guarantee for arbitrary unknown exceptions or changed input
trees. The immutable input pins and the completed mapper predicates are part
of this bound. If complete serialization nevertheless exceeds 2 MiB, or any
write/fsync/close fails, the existing retention failure path reports failure
and a bounded terminal summary. It does not truncate a JSON tree into a claimed
complete result. Partial on-disk files and original raw streams are retained.

## Lifecycle and capacity

The inherited OS ceilings remain CPU 120/150 seconds, AS 512 MiB, FSIZE
64 MiB, FD 64, CORE 0, one eligible CPU, nice at least 15, owner alarm 180
seconds, parent wait 195 seconds and cleanup wait 5 seconds. They are upper
limits, not a claim that the computation needs those resources or must finish.
The launcher remains byte-identical to the accepted r388 parent. The owner
changes only the fixed task, input admission/use/after binding, saved8 call,
result scope/2 MiB complete cap and entered/returned summary fields.

The independent outer stdout/stderr capture is required even for an owner
admission failure. Its 2 MiB per-file value is a readback/retention acceptance
cap, not an OS rlimit. The child streams separately inherit 64 MiB FSIZE each.
Source/input copies are below 2 MiB; allowing 128 MiB for both child streams,
2 MiB for RESULT, 4 MiB for accepted outer streams, and 4 MiB for START,
transport receipts, freeze and remaining files gives less than 140 MiB of
accepted retained artifacts. The unchanged 256 MiB free-space floor leaves
room but does not reserve disk against other writers. No aggregate cgroup or
hard real-time bound is claimed.

Both source and input identities and the complete interpreter hash are
checked before and after the call. The actual three byte strings used by the
entry receive their own freshly checked pins in `inputs_used`. Failed final
identity checks preserve the prior primary error and produce nonzero status.
An interrupted final identity pass retains its observed prefix; no unobserved
file is marked unchanged. The launcher preserves full original child streams,
records attempted/returned/terminal state separately and bounds kill/reap for
every acquired nonterminal child. A Popen exception without a child handle is
not evidence of zero process creation. No retry is part of this request.
