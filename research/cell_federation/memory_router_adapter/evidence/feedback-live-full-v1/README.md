# Live state-dependent Memory feedback: complete retained evidence

The first live suite remains **failed**. Its L01 control completed two fixed 60-transition trajectories before two collector reads failed because the required byte limit was omitted. Both original trajectories were later accepted by independent readback of their original files, with zero replay. A separate, prospectively frozen continuation executed only the previously unattempted L02–L04 controls and passed.

## Asset and source identity

The complete artifact is `HCSN_LIVE_FEEDBACK_FULL_V1.zip`, intended for the repository's draft research release `research-cell-federation-20261228-f83`. Release attachment publication is a separate root-owner action; this commit does not assert that upload has completed.

| Item | Exact identity |
| --- | --- |
| Full ZIP bytes | 73,035,944 |
| Full ZIP SHA256 | 697e5e99e3a2f16e1a7253e5403186c66cfb71e83a4b30da2e9af0f3bba127f3 |
| ZIP members / payload | 371 / 369 |
| Continuation run files | 198 |
| Original live source commit | aa213483366181ed36d011c622f3f9b2437ddb94 |
| Continuation source commit | 469556c71b0f9317af06e7783c453b5b72c9d3d5 |
| Continuation source manifest SHA256 | 7711fee2e00a3ef786fb8d9ec6d4f064afbc3e629e3afa1bcf224545fdb19913 |

`INDEX.json` is the exact original seal index. Its absolute paths identify the original evidence locations; they are provenance, not portable output destinations. `ARCHIVE_MANIFEST.json` identifies the complete inventory and nested archives. The large original ZIP from local evidence commit `2b1d64c2ae4b629f033645dc5e8f905186d9051c` is retained byte-for-byte inside the release artifact; that large Git commit is deliberately omitted from integration.

## Actual work and outcomes

| Actual phase | Rust children / predictions | Public API requests / returns | Host pair returns | Read-only risk returns | Publications |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original L01 | 122 / 122 | 366 / 366 | 240 | 249 | 124 |
| Continuation L02–L04 | 6 / 6 | 18 / 18 | 5 | 15 | 5 |
| Combined charged work | 128 / 128 | 384 / 384 | 245 | 264 | 129 |

The 129 publications comprise 122 state transitions, five cold initializations and two context closures. G01 used two real threads and zero model calls. Source preparation, readback and archiving introduced no model, Cell backend or risk API calls.

Each actual Memory prediction used the existing compiled Rust HMCELL3 four-head readout. The two-state HCSN function and peer mixing in this live experiment ran on the host. This experiment invoked HIA zero times. It performed no head update, new statistical reservation, reward claim or semantic utility measurement.

L01 used two independently cold-initialized contexts in one continuing owner. Each had 60 actual batch transitions, independently aged value/feature/memory reads, fixed parameters, complete readout provenance and retained latest materialized input records. Both original terminal states satisfy the registered finite envelope and actual residual inequality. This is fixed-map feedback, not adaptive head training.

L02 retained one real pair return but published no partial batch: state, clock and history remained at the cold center, and the owner was poisoned. L03 published both actual cell returns once; the injected logging failure after publication preserved the new state and clock and poisoned the owner. L04 observed a failed nonblocking acquire on the same bottom-level input lock while the owner held it; publication preceded actual revocation, both threads joined, and the denied followup dispatched no additional model or host pair.

## Retained original evidence

The outer archive includes:

- `original-first-seal/EVIDENCE.zip`: the unchanged 26,515,820-byte first archive, SHA256 `7996928e6102f850fad2bdba5157f6912e924b4cfd664ae0126460b5969723da`; 2,953 members and 2,949 payload originals, including actual G01/L01 files, original suite failure, two failed posthoc readers and the corrected successful reader.
- `prospective-continuation-plan/SOURCES.zip`: the unchanged 46,964,204-byte execution package, SHA256 `0926cf796cde0625afbe47d6c14ddf032f53213a2d7cabcaa37681754d4331e6`; 436 members, including 138 project sources, the 230-file compiled leaf, the actual existing binary and pinned risk inputs.
- `actual-continuation/`: all 198 actual continuation files, including six exact-PID finishes, 66 Rust prefix records, full request/return bytes, three owner failure states, authority journals, risk observations and thread evidence.
- `continuation-independent-readback/`: the complete readback script, control invariants, actual nested cost scopes and source bindings. The five integer receipt equalities were posthoc arithmetic checks, not backend re-execution.
- Source-freeze diffs, original startup commands, independent root/runtime reviews and all nine listed durable-job directories.

`DURABLE_JOB_ROLES.json` is an additional read-only attribution receipt. Every listed request and terminal was compared to the corresponding already-sealed ZIP member. In particular, job `1a2bdc392ed-49c7-b143` is HCSN protocol source preparation and exited zero; it is not a model call. This clarification does not modify the archive.

The changes to the original 130 project files consist of two explicit `MAX_CONTROL` arguments and their imports. Eight new protocol, binding and runner files define the separate continuation. The 128 other original project files and all scientific thresholds and functions remain byte-identical. G01 reuse checks a conservative static import closure of 22 source files against original before/after observations; it does not claim that the original G01 recorded dynamic `sys.modules`.

## Verification and restoration

Download the exact asset, then verify its size, whole-file digest, manifest, every outer payload and CRC using the small index in this directory:

~~~python
import hashlib, json, pathlib, zipfile
index = json.loads(pathlib.Path("INDEX.json").read_bytes())
path = pathlib.Path("HCSN_LIVE_FEEDBACK_FULL_V1.zip")
assert path.stat().st_size == index["archive"]["bytes"]
assert hashlib.sha256(path.read_bytes()).hexdigest() == index["archive"]["sha256"]
with zipfile.ZipFile(path) as archive:
    assert archive.testzip() is None
    manifest_raw = archive.read("ARCHIVE_MANIFEST.json")
    assert hashlib.sha256(manifest_raw).hexdigest() == index["manifest"]["sha256"]
    manifest = json.loads(manifest_raw)
    rows = []
    expected = {"ARCHIVE_MANIFEST.json"}
    for shard in manifest["shards"]:
        name = pathlib.Path(shard["path"]).name
        raw = archive.read(name)
        assert len(raw) == shard["bytes"]
        assert hashlib.sha256(raw).hexdigest() == shard["sha256"]
        rows.extend(json.loads(raw)["members"])
        expected.add(name)
    for item in rows:
        raw = archive.read(item["path"])
        assert len(raw) == item["bytes"]
        assert hashlib.sha256(raw).hexdigest() == item["sha256"]
        expected.add(item["path"])
    assert len(rows) == index["payload_files"]
    assert len(archive.namelist()) == len(expected) == index["ZIP_members"]
    assert set(archive.namelist()) == expected
~~~

After verification, extract into a new directory. The original first archive and continuation source package are ordinary nested ZIPs, each with its own member manifest. They contain the actual executed bytes; no reconstruction from a newer branch is necessary. Original machine paths inside journals remain provenance strings. Extracting the asset does not grant authority to rerun models, reset an owner, mint risk allocations or reinterpret the failed first suite as passed.

For scientific review, start with `seal/RESULT_SUMMARY.json`, the two independent readback reports and `actual-continuation/cases/L04/THREAD_RESULTS.json`. Nested outer/qualification/case/Rust API timings are retained separately and must not be summed. This evidence supports finite numerical stability and the registered owner failure behavior; it does not establish learning utility, distributed latency or training speedup.
