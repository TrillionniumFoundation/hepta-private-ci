# Explicit checked-SHR research profile: implemented and proved

This continuation implements an isolated, explicitly selected Safe Core profile
for u64 checked logical right shift. The frozen Q56 `mul` and `boundary` Core,
object and final ELF bytes completed all five original proof obligations under
this new independent model. The installed HIA service was not changed; its
original V1 `unsupported` receipts remain unchanged.

## Actual outcome

The successful original x230 process is `1a2c7d2d23e-49c7-24c73`, exit 0, with
remote evidence at `/home/qian/hepta-hia-shr-research-0a2c-20261230-r2`.
It copied and bound 311 package files plus five original checkout resources.
Only `hia_safe_core.py` and `hia_safe_core_x64.py` changed in the isolated copy.
All 316 installed source/resource bytes were checked unchanged after the proof.

| Check group | Observed outcome |
| --- | --- |
| Dynamic u64 SHR, zero-count ZF/CF, count 1/63 carry, RCX alias, frozen mul/boundary | 8 complete independent SMT validations |
| Deleted count guard, clobbered ZF/CF, wrong carry bit, late RCX count | 5 actual SAT counterexamples |
| Old V1/V2 SHR, u32 SHR, DIV, arithmetic-shift opcode | 5 exact expected refusals |
| Decoder register/prefix/width/operation boundaries | 27 checks passed |
| Candidate native execution during this proof continuation | 0 calls |

All 18 validation/negative-control cases matched their expected outcomes. The
65 retained SMT queries have matching per-query SHA-256 records. Their results
are original solver observations, not regenerated expected-result files.

Each positive validation preserved the original obligation inventory:

1. Caller contract nonvacuity: SAT.
2. Machine memory access violations: UNSAT.
3. SysV stack/register preservation violations: UNSAT.
4. Missing terminal model outcomes: UNSAT.
5. Core/final-image return, abort or caller-byte disagreement: UNSAT.

The solver was Z3 4.15.4. Its binding SHA is
`47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61`;
its library SHA is
`56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3`.
The frozen modules retained the original 60,000 ms maximum validation budget;
small controls used 15,000 ms. No solver deadline or original obligation was
relaxed. The operator job requested 128 MiB and one CPU's quota.

## Precise implementation

The new, uninstalled selector is `profile_version=4`, with artifact profile
`hia.safe-core.unsigned-acyclic-u64-shr.supplied-elf.x86_64.research-v1`.
It extends the existing unsigned subset only with `int.shr.checked` whose
operands/result are exactly u64. Old inventories, default selection, signed
shifts, narrow shifts and integer division remain unchanged.

For original Core operands `x,c`, the independent source model splits execution
before computing a normal output:

\[
c\ge64\Rightarrow\mathrm{abort},\qquad
c<64\Rightarrow\mathrm{result}=\operatorname{LShR}_{64}(x,c).
\]

The independent decoder accepts only REX.W D3 `/5`, register mode, with the
reviewed prefix/extension fields. It does not accept SAR, SHL, memory forms,
narrow operands, repeated prefixes or unreviewed instructions.

The machine model reads **both old operands** before writing any destination:

\[
k=\mathrm{oldRCX}\mathbin{\&}63,\qquad
r=\operatorname{LShR}_{64}(\mathrm{oldDestination},k).
\]

If `k=0`, destination, CF and ZF are unchanged. Otherwise, ZF is `r=0`, and CF
is bit `k-1` of the old destination. This also covers destination RCX. The
existing closed condition-code inventory observes only CF/ZF; no new claim is
made about unmodeled flags or conditions.

These hardware semantics were checked against Intel's official
[SAL/SAR/SHL/SHR description and operation](https://cdrdv2-public.intel.com/671110/325383-sdm-vol-2abcd.pdf#page=1335)
and [flags specification](https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2b-manual.pdf#page=587).
REX.W selects a six-bit count mask; zero effective count preserves flags. The
Core count guard and the CPU mask remain separate semantics.

## Counterexamples that distinguish wrong implementations

| Mutant | Actual solver witness | Disagreement |
| --- | --- | --- |
| Remove original count guard | `x=18446742974197923584, count=72` | Core aborts; unguarded machine returns `72057589742960639` |
| Clobber zero-count ZF | `x=18446744073709551615` | Core result 1; faulty machine result 0 |
| Clobber zero-count CF | `x=0` | Core result 1; faulty machine result 0 |
| Take the wrong shifted-out bit | `x=1` | Core result 1; faulty carry result 0 |
| Read count after updating RCX | `x=18014398264668855328` | Core result `4194303943`; late-count result `140737486442725432` |

Every SAT witness belongs to the original final refinement obligation. The
arithmetic-shift replacement is rejected by the new strict decoder; it is not
misreported as a SAT result. Faulty images were never executed.

## Exact frozen subjects

| Subject | Canonical Core SHA | Final ELF SHA |
| --- | --- | --- |
| mul | `50ab338fb091eb263d9c6dc5c2a080590aa340c553ab32b8b1929555f72b5115` | `26af682c2eb48bf77f183dece26dc5e5e2408ba244ae55d0077cae443d4c2dbd` |
| boundary | `9688a06782b24ec36383b10c91e9514825acffe5026c59f721ab50e984a7f9c0` | `1ba7f7cfbd791112104fdb32dba8741fe328ef97cd111eb30d8afade2e6e78ea` |

The input Core bytes are also identical, not merely semantically equivalent.
Complete original bundles were checked before preparing proof subjects. The
proof process forbade imports of the native producer, encoder and object writer;
fixture compilation occurred in a separate process. No producer re-emission was
used to establish the independent machine-code result.

## Review, reproduction and retained evidence

- [checked_shr_profile.patch](checked_shr_profile.patch) is the minimal upstream
  change against exact original Safe Core source bytes.
- [PROFILE.json](PROFILE.json) binds original/candidate source SHAs and the patch.
- [build_patch.py](build_patch.py) reproduces the patch from the pinned baseline.
- [prepare_isolated.py](prepare_isolated.py) copies sources/resources, applies
  the patch with zero fuzz, verifies exact changes, and preserves the installation.
- [prepare_cases.py](prepare_cases.py) retains positive/negative subjects without
  executing any image.
- [prove.py](prove.py) performs independent validation in a fresh process and
  preserves queries, partial outcomes, refusals and counterexamples.
- [run_02/evidence/proofs/RESULT.json](run_02/evidence/proofs/RESULT.json) contains
  the complete actual result index. Per-case directories contain full reports.
- [run_02/EVIDENCE.tar.gz](run_02/EVIDENCE.tar.gz) retains all 319 evidence files
  plus their manifest; archive SHA is
  `2d0aee26c555ba4ab7949c6af6410340ee396ae9fe6be50e9dedede4795bf031`.

Patch SHA: `47eb0a897900d1998d27fb0921b8560618ce1ee893eb8aeb97bc708e208e792d`.
Candidate Core model SHA:
`d5ee2770b2a28ee624a080950efb0b15d8bcbac792eadb502661f3dfe5bebac9`.
Candidate decoder/model SHA:
`71defecb797281f66b67d022c7828cf3490cb31682fa15ffab7cbc57b1bca7bc`.

The original run 01 exited 1 while preparing fixtures: the sparse checkout had
omitted original `pyproject.toml` and four ABI resources. No solver/native
candidate call was made in that failed run. The correction copied those exact
original resources, preserving the source-owned lookup predicate. Its payload,
stderr and failed process status remain in `run_01`; local patch-generation
context mismatches remain in [PREPARATION_FAILURES.json](PREPARATION_FAILURES.json).

## Qualification boundary

This is all-input refinement in the explicitly identified independent research
model and its existing trusted Python/ELF/Z3 assumptions. It is not a
kernel-checked complete ISA theorem, an installed service receipt, an adopted
candidate or production release qualification. The original service's V1
unsupported results are untouched. Runtime owner selection, upstream review and
release qualification remain separate responsibilities.

The frozen `ready` module still requires a separate u64 DIV extension. No
integer division or full HCSN flow qualification is claimed by this SHR profile.
