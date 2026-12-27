"""Render the retained repeated-group measurements without selecting repetitions."""
import csv
import json
from pathlib import Path
import statistics


def main():
    root = Path(__file__).resolve().parent
    output = root / "reusable_group"
    result = json.loads((root / "reusable_group_followup_attempt_01/RESULTS.json").read_text())
    configs = result["configs"]
    text = """# Reusable immutable router group: measured follow-up

The new group removes repeated complete-router validation while preserving
every numerical decision and binding. All 144 benchmark processes and six
controls passed. Full-size route-call medians are lower in this run, but a
dependable end-to-end speedup is **not established**: the unaffected pooled
control varies substantially and smaller-prefix route measurements reverse.
The learned router's quality deficit is unchanged; adoption remains pooled.

## Frozen design and correctness

The [protocol](PROTOCOL.md) was recorded before production edits and timing.
It fixes N = 1, 16, 256, 2318, six paired configurations, one warmup, and five
cyclic measured repetitions at each N. All models, folds, calibration choices,
the complete 60-class action axis, and original query order remain unchanged.
These are prefixes of the retained public reused fixture, not fresh hidden
data or independent users. No compiler or tool relocation was scheduled
during measurement; the shared host was not CPU-isolated.

One-shot shared routing and reusable-group routing use the same qualified
source and Cargo libraries. The build flag selects the API path. Both perform
one native router forward per learned request, four original policy decisions,
and four selected child evaluations. Eager additionally performs sixteen
unselected child evaluations. The reusable constructor consumes the existing
policy vector once; pooled constructs no group. The 65,536-byte buffered
journal is flushed and file/directory-synchronized before child execution.

Every output row, all 60 scores, selected action digests and journal bytes
equal their matching original integer-verified prefixes. The six controls
retain unselected-poison success, eager/selected-poison failures, expected-head
digest rejection before encoding, and request/feature rebinding rejection.
The [raw results](../reusable_group_followup_attempt_01/RESULTS.json) retain
every observation, including warmups and slow runs. No model was refitted.

## Complete process measurements

All values below are medians of five measured runs. CPU is child-process user
plus system time. Wall includes parsing, model validation, common policy
construction, group setup, encoding, inference, journaling/synchronization,
serialization and process transport. All arms load the full model bank.

| N | Mode | One-shot wall ms | Reusable wall ms | One-shot CPU ms | Reusable CPU ms |
| ---: | --- | ---: | ---: | ---: | ---: |
"""
    for size in [1, 16, 256, 2318]:
        for mode in ["pooled", "learned_lazy", "learned_eager"]:
            a, b = [configs[f"{size}/{variant}/{mode}"] for variant in ["one_shot", "reusable"]]
            text += f"| {size} | {mode} | {a['wall_ns']['median']/1e6:.3f} | {b['wall_ns']['median']/1e6:.3f} | {a['cpu_seconds']['median']*1000:.3f} | {b['cpu_seconds']['median']*1000:.3f} |\n"
    text += """
At N=2318 the pooled paths, which construct no group and execute no router,
have wall medians 114.812 versus 75.871 ms. Their ranges are 86.216–744.479
and 66.624–93.339 ms. Thus the entire learned-path wall difference cannot be
assigned to removed validation. Lazy ranges are 157.254–609.949 versus
137.729–243.751 ms; eager ranges are 207.706–357.933 versus 258.014–592.823 ms.
All outliers remain. Timing medians across different studies are not treated
as a controlled comparison.

## Construction and per-call routing

The timer brackets the actual native routing API call identically in both
builds; it excludes encoding, journals, child evaluation and JSON. Both timers
include their own overhead. Constructor cost includes validation and boxing
after common policy construction. The last two columns below are medians of
each process's `(route_ns + constructor_ns) / N`, not sums of separate medians.

| N | Mode | One-shot route µs/query | Reusable route µs/query | Constructor µs | One-shot incl. setup µs/query | Reusable incl. setup µs/query |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
"""
    for size in [1, 16, 256, 2318]:
        for mode in ["learned_lazy", "learned_eager"]:
            a, b = [configs[f"{size}/{variant}/{mode}"] for variant in ["one_shot", "reusable"]]
            amortized = []
            for variant in ["one_shot", "reusable"]:
                rows = [r for r in result["observations"] if r["queries"] == size and r["mode"] == mode
                        and r["variant"] == variant and r["repetition"] >= 0]
                amortized.append(statistics.median((r["route_measurement_ns"]["route_api_total"] +
                    r["route_measurement_ns"]["group_constructor"]) / size / 1000 for r in rows))
            text += f"| {size} | {mode} | {a['route_api_ns_per_query']['median']/1000:.3f} | {b['route_api_ns_per_query']['median']/1000:.3f} | {b['constructor_ns']['median']/1000:.3f} | {amortized[0]:.3f} | {amortized[1]:.3f} |\n"
    text += """
The predeclared full-N route deltas are +0.713 µs/query for lazy and
+1.042 µs/query for eager. Constructor medians are 0.751 and 0.801 µs.
The fixed formula `floor(constructor_median / route_delta) + 1` gives nominal
break-even estimates of **2 requests for lazy and 1 for eager**. They are
conditional finite-sample estimates, not demonstrated amortization guarantees.
In particular the actual N=1 eager route-plus-setup median is 7.241 µs versus
6.870 µs one-shot, and its full-process median is also higher. N=16 lazy and
N=256 eager show clear route-cost reversals. These counterexamples prevent
treating the full-N estimates as a universal break-even bound.

The fixture clones a common router: 441 weights and seven biases are immutable
Arc allocations shared across policies. Rust 1.96 can short-circuit their
equality by pointer identity. The removed checks are real but generally cheap;
this is not a repeated full-parameter-scan benchmark. Independently allocated
equal routers are tested for correctness only. [COST_MODEL.md](COST_MODEL.md)
separates the ownership accounting from measured timing.

## API proof and qualification

`CellCircuitRouterGroupV1::new` owns 1–32 policies in a private boxed slice and
compares complete router values once. There is no mutable policy accessor,
Default, serialization constructor, raw-parts API or raw-output injection.
Every later method borrows the immutable group. The original private numerical
and per-policy decision builders remain shared with the one-shot API. Selected
dispatch checks the policy index and delegates all original binding checks.
The group does not cache a previous batch's output or grant effect/currentness
or topology authority. [INVARIANTS.md](INVARIANTS.md) and the independent review
record give the ownership argument.

The full original intelligence workspace gate passed **118/118 tests, zero
skipped**, including eight new group tests; scoped `just fix` and final
`just fmt` passed. A concurrent-test `needless_collect` warning is retained:
the collection starts all workers before any join; replacing it with the
suggested lazy iterator would join before starting the next worker. No
automatic source edit was applied and tests were not rerun after fix/format.

The initial release build was SIGKILLed while building the existing
`lane_f_shadow_vertical` test; its precise compiler/linker subphase was not
observed. Its full log, command, and source manifest remain in
`qualification_attempt_01/`. After verified obsolete-cache reclamation, the
retry retained one Cargo job and limited only the observed LLD linker's worker
count to one using its documented flag. Optimizations, tests, lints,
dependencies and the full workspace were unchanged.

The inventory initially included generated `target/nextest/local/junit.xml`.
That successful-test output changed, yielding a false source-change report.
The original report and explicit classification correction are retained.
Excluding only the generated report, **all 10,448 source/build-context files
are identical before tests and after fix/format**. This includes the prior
10,445 files, the two new owned source/doc paths, and one additional unchanged
vendored Cargo.lock. No source mismatch was waived.

## Provenance and limits

The qualified route source SHA256 is
`02ecc5a1f06d437fc71fc3eba527d52f53443ba031d0ae72bdfeb43bb2ae9949`.
Builds 05/06 retain both binaries and their exact 193-file source archives.
Their source and library pins match within this pair. The complete qualified
mirror includes earlier validated learning-ledger additions relative to the
third-study mirror; the unqualified exact-patch work was excluded. Canonical
CellHead and shared-encoder execution sources remain unchanged. Formatting
of copied research sources is recorded separately; all prior snapshots and
the frozen prior code/docs archive retain the exact earlier bytes.

The four studies now retain **276 driver invocations** (252 benchmark runs and
24 controls). The old 126 invocations, original pack, and prior publication
manifest remain intact. `evidence_pack_v2/` verifies **728 exact raw records**
using 37 unique bodies; 166,784,141 bytes of original local containers are
represented by 5,761,901 pack bytes. Original local containers and binaries
remain retained. Gzip-container bytes can vary across zlib versions; exact raw
native bytes and original container hashes are independently recorded.

This stage establishes safe reuse and exact numerical equivalence, with
positive full-size inner-loop medians and substantial timing uncertainty.
It provides no new training result, network scaling measurement, reward
verification, foundation-model capability or learned-router adoption.
"""
    (output / "RESULTS.md").write_text(text)
    columns = ["queries", "variant", "mode", "repetition", "wall_ns", "cpu_user_seconds",
               "cpu_system_seconds", "constructor_ns", "route_api_total_ns", "request_bytes",
               "reply_bytes", "journal_bytes", "encoder_calls", "router_calls", "selected_calls", "direct_calls"]
    with (output / "observations.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in result["observations"]:
            record = {key: row[key] for key in columns[:7] + columns[9:12]}
            record.update(constructor_ns=row["route_measurement_ns"]["group_constructor"],
                route_api_total_ns=row["route_measurement_ns"]["route_api_total"],
                encoder_calls=row["counters"]["encoder_driver_calls"], router_calls=row["counters"]["route_api_completed"],
                selected_calls=row["counters"]["selected_api_completed"], direct_calls=row["counters"]["direct_head_completed"])
            writer.writerow(record)
    print(json.dumps({"report": str(output / "RESULTS.md"), "observations": len(result["observations"])}))


if __name__ == "__main__":
    main()
