"""Capture a minimal immutable input for an offline startup-failure diagnosis.

Never imports a trading module, starts a service, connects to IB, or modifies a
runtime file. Financial identifiers and amounts stay in the private archive.
All source and live inputs are read-only; new files are confined to this owner.
"""
from pathlib import Path
import collections
import hashlib
import json
import os
import shlex
import stat
import subprocess
import time
import zipfile

COMMIT = "9682ccade08f936c1ffe48952e3036d06244a684"
ROOT = Path("/home/alex/work/heptatrader-price-bootstrap-20261102")
DEST = Path("/home/alex/.local/state/hepta-compute/wsp-20a6-cash-shadow-20261202-v1")
CONFIG = Path("/home/alex/.config/heptatrader/execution.env")
BASELINE = Path("/home/alex/.config/heptatrader/credentials/hepta-fx-cash-baseline")
STATE = Path("/home/alex/.local/state/heptatrader/execution")
TYPES = {"place_sent", "flatten_sent", "broker_order_accepted", "broker_execution", "broker_order_status"}


def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def version(p):
    s = p.lstat()
    assert stat.S_ISREG(s.st_mode), "regular file required"
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def read(p):
    before = version(p)
    b = p.read_bytes()
    assert before == version(p), "source changed while read"
    return b, {"path": str(p), "version": before, **pin(b)}


def unique(pairs):
    d = {}
    for k, v in pairs:
        assert k not in d, "duplicate JSON key"
        d[k] = v
    return d


def main():
    start, cpu = time.monotonic(), time.process_time()
    os.umask(0o077)
    DEST.mkdir(parents=True, exist_ok=False)
    manifest = {"schema": "hepta.readonly.cash-startup-snapshot.v1", "source_commit": COMMIT,
                "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "no_service_or_broker_effect": True, "sources": {}, "inputs": {}}
    files = {}
    for name in ("HeptaTrade/oms_journal.cpp", "HeptaTrade/oms_journal.h",
                 "HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp",
                 "HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.h",
                 "HeptaTrade/execution/ib_paper_execution_runtime_state.cpp",
                 "HeptaTrade/execution/ib_paper_execution_runtime_config.cpp",
                 "HeptaTrade/execution/ib_paper_execution_profile.cpp",
                 "HeptaTrade/execution/ib_paper_execution_runtime_internal.cpp"):
        p = subprocess.run(["git", "-C", str(ROOT), "show", COMMIT + ":" + name],
                           capture_output=True, timeout=10)
        if p.returncode != 0:
            manifest.setdefault("missing_optional_sources", []).append(name)
            assert name not in {"HeptaTrade/oms_journal.cpp", "HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp"}, "required pinned source unavailable: " + name
            continue
        files["source/" + name] = p.stdout
        manifest["sources"][name] = pin(p.stdout)
    raw_env, manifest["inputs"]["environment"] = read(CONFIG)
    env = {}
    for line in raw_env.decode().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:]
        key, val = line.split("=", 1)
        parts = shlex.split(val, comments=True)
        assert len(parts) <= 1 and key not in env, "unambiguous dotenv field"
        env[key] = parts[0] if parts else ""
    selected = {k: env.get(k, "") for k in (
        "HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID", "HEPTA_IB_EXECUTION_DOMAIN_ID",
        "HEPTA_IB_PAPER_ACCOUNT", "HEPTA_IB_PAPER_CLIENT_ID", "HEPTA_IB_PAPER_MAX_GROSS_POSITION",
        "HEPTA_IB_PAPER_QUOTE_CONTRACTS", "HEPTA_IB_PAPER_USER_SCOPE", "HEPTA_IB_PAPER_CRYPTO_AGENT_ID")}
    files["private/SELECTED_CONTEXT.json"] = json.dumps(selected, sort_keys=True).encode()
    base, manifest["inputs"]["baseline"] = read(BASELINE)
    assert base.startswith(b"HFX1\n"), "original baseline grammar"
    files["private/BASELINE.txt"] = base
    checkpoint = STATE / "ib-fx-cash-restart-attestation"
    att, manifest["inputs"]["restart_attestation"] = read(checkpoint)
    assert att.startswith(b"HFXR1\n"), "original restart checkpoint grammar"
    files["private/RESTART_ATTESTATION.txt"] = att
    times = []
    for line in att.decode().splitlines()[1:]:
        if not line:
            continue
        fields = line.split("|")
        assert len(fields) == 9, "capture known restart record field count"
        times.append(int(fields[6]))
    assert times and all(v > 0 for v in times)
    cutoff = max(times)
    journal, manifest["inputs"]["journal"] = read(STATE / "oms-journal.jsonl")
    kept, counts = [], collections.Counter()
    total, matched_source = 0, 0
    sources = {"agent:" + selected["HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID"],
               "agent.tool:" + selected["HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID"]}
    for line in journal.splitlines():
        assert time.monotonic() - start < 40, "read-only snapshot budget"
        if not line:
            continue
        event = json.loads(line, object_pairs_hook=unique, parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
        total += 1
        assert isinstance(event, dict) and type(event.get("ts_ms")) is int
        if event["ts_ms"] <= cutoff or event.get("source") not in sources:
            continue
        matched_source += 1
        if event.get("event") in TYPES:
            kept.append(line + b"\n")
            counts[event["event"]] += 1
    files["private/RELEVANT_ORIGINAL_LINES.jsonl"] = b"".join(kept)
    manifest["selection"] = {"native_time_cutoff_ms": cutoff, "all_journal_records_JSON_parsed": total,
        "post_cutoff_matching_source_records": matched_source, "relevant_raw_records": len(kept),
        "event_type_counts": dict(counts), "crypto_instrument_filter_not_yet_applied": True,
        "selection_scope": "time, source, and five relevant event kinds only; preserve raw original lines and order; not a native parser qualification"}
    for key in ("environment", "baseline", "restart_attestation", "journal"):
        assert version(Path(manifest["inputs"][key]["path"])) == manifest["inputs"][key]["version"], "whole capture source stability"
    manifest["cost"] = {"CPU_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - start}
    manifest["members"] = {name: pin(data) for name, data in files.items()}
    files["MANIFEST.json"] = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    archive = DEST / "CASH_SHADOW_INPUTS.private.zip"
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    data = archive.read_bytes()
    receipt = {"archive": str(archive), **pin(data), "selection": manifest["selection"],
               "input_pins": manifest["inputs"], "cost": {"CPU_seconds": time.process_time() - cpu,
               "wall_seconds": time.monotonic() - start}, "production_files_modified": 0, "broker_connections": 0}
    (DEST / "RESULT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
