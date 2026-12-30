"""Create fixed private lineage-only unseen inputs. No model imports/evaluation."""
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import wave


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def prepare():
    here = Path(__file__).resolve().parent
    rule_raw = (here / "HOLDOUT_RULE.declared.json").read_bytes()
    rule = json.loads(rule_raw)
    audit_raw = (here / "FSDD_POOL_EXPOSURE_AUDIT.private.json").read_bytes()
    audit = json.loads(audit_raw)
    assert audit["cross_research_exposure_union_count"] == 3000
    assert audit["cross_research_unexposed_count"] == 0
    rows = {r["filename"]: r for r in audit["records"]}
    exposed, evidence = set(), []
    pattern = re.compile(r"[0-9]_(?:george|jackson|lucas|nicolas|theo|yweweler)_[0-9]+\.wav")
    for name in (here / "EXPOSURE_QUERY.paths.txt").read_text().splitlines():
        raw = Path(name).read_bytes()
        names = set(pattern.findall(raw.decode()))
        assert names <= rows.keys()
        exposed |= names
        evidence.append({"path": name, "bytes": len(raw), "sha256": sha(raw), "record_count": len(names)})
    expected = set()
    for speaker in ("george", "jackson", "lucas", "nicolas", "theo", "yweweler"):
        pool = [n for n in rows if n.split("_")[1] == speaker]
        expected.update(sorted(pool, key=lambda n: (hashlib.sha256(
            f"hepta-fsdd-subset-v1:2961:{speaker}:{n}".encode()).digest(), n))[:64])
    assert exposed == expected and len(exposed) == 384
    keys = ("source_sha256", "pcm_prefix_sha256", "length_and_pcm_sha256")
    excluded_hashes = {key: {rows[n][key] for n in exposed} for key in keys}
    seen, eligible = {key: set() for key in keys}, []
    for name, row in sorted(rows.items()):
        if name in exposed or any(row[key] in excluded_hashes[key] for key in keys):
            continue
        if any(row[key] in seen[key] for key in keys):
            continue
        for key in keys:
            seen[key].add(row[key])
        eligible.append(name)
    assert len(eligible) >= rule["count"]
    chosen = sorted(eligible, key=lambda n: (hashlib.sha256(
        (rule["selection_namespace"] + n).encode()).digest(), n))[:rule["count"]]
    records = [{**rows[n], "ranking_sha256": sha((rule["selection_namespace"] + n).encode())}
               for n in chosen]
    manifest = {"schema": "hepta.speech-stage-d-lineage-unseen64.v1", "rule": rule,
                "rule_sha256": sha(rule_raw), "pool_audit_sha256": sha(audit_raw),
                "lineage_exposure_count": len(exposed), "lineage_eligible_count": len(eligible),
                "cross_project_exposed_count": 3000, "cross_project_unexposed_count": 0,
                "lineage_exposure_evidence": evidence, "records": records,
                "sample_rate": 8000, "samples_per_example": 4096,
                "normalization": "float32(pcm_s16le)/32768 then float64",
                "frozen_before_model_evaluation": True, "model_evaluations": 0, "files": {}}
    out = here / "lineage_private"
    out.mkdir(mode=0o700)
    # Durable member identities precede actual PCM preparation.
    (out / "MEMBERS.frozen.private.json").write_bytes(encode(manifest))
    prefixes, lengths = [], []
    for row in records:
        raw = (Path(audit["pool_root"]) / row["filename"]).read_bytes()
        assert sha(raw) == row["source_sha256"]
        with wave.open(io.BytesIO(raw), "rb") as f:
            assert (f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getcomptype()) == (1, 2, 8000, "NONE")
            length = min(f.getnframes(), 4096)
            pcm = f.readframes(length) + bytes(2 * (4096 - length))
        assert length == row["valid_samples"] and sha(pcm) == row["pcm_prefix_sha256"]
        prefixes.append(pcm); lengths.append(length)
    for name, payload in (("speech.lineage_unseen.s16le", b"".join(prefixes)),
                          ("speech.lineage_unseen.valid.u32le", struct.pack("<64I", *lengths))):
        (out / name).write_bytes(payload)
        manifest["files"][name] = {"bytes": len(payload), "sha256": sha(payload)}
    (out / "MANIFEST.private.json").write_bytes(encode(manifest))
    return {"lineage_eligible": len(eligible), "selected": len(chosen), "global_unexposed": 0,
            "manifest_sha256": sha(encode(manifest)), "rule_sha256": sha(rule_raw), "model_evaluations": 0}


if __name__ == "__main__":
    print(json.dumps(prepare(), sort_keys=True))
