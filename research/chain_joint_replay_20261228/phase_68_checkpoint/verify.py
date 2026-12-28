"""Audit assignment and readback totals from the recorded local checkpoint run."""
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
ROOT = "c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c"
SOURCE = "0392b8c42a10ccb91f6c8e7643a3deb84cfa14431c0123ad81041a6c9c677c99"
TRANSFER = "d096d0ebed4a021e4419afdfffee81dcc8ccc5f63de5578fa370443c484b1473"
COMPARISON = "82322cf80b9ee55f4e47b71b01bc90440a1ef9ca59d557ff7ca292673f207969"


def check(condition, label):
    if not condition:
        raise ValueError(label)


def read(name, digest):
    raw = (HERE / name).read_bytes()
    check(sha256(raw).hexdigest() == digest, name)
    return json.loads(raw) if name.endswith(".json") else None


def compute():
    read("transfer.py", SOURCE)
    run = read("transfer.json", TRANSFER)
    report = read("compare.json", COMPARISON)
    check(run["program"] == SOURCE and run["manifest"] == ROOT, "checkpoint")
    check(run["local_only"] and run["independent_domains"] == 0, "operator scope")
    sizes = run["lengths"]
    total = sum(sizes)
    check(total == 403322992 == run["bytes"] and len(sizes) == 208, "sum")
    check(all((n - 128) % 4 == 0 and n > 128 for n in sizes), "header")
    check(sum((n - 128) // 4 for n in sizes) == 100824092, "float count")
    roles = range(3)
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i])
    omissions = [set() for _ in roles]
    missing = [0] * 3
    for i in order:
        k = missing.index(min(missing))
        omissions[k].add(i)
        missing[k] += sizes[i]
    check([total - n for n in missing] == run["sizes"], "bytes by role")
    check([len(sizes) - len(g) for g in omissions] == run["counts"], "chunks by role")
    check(sum(run["sizes"]) == total * 2 and all(missing), "nontrivial double cover")
    check(len(run["trials"]) == 3 and len(set(run["digests"])) == 3, "trial count")
    times = []
    for omitted, row in enumerate(run["trials"]):
        check(row["omitted"] == omitted, "trial ordering")
        check(row["repair_sha256"] == run["digests"][omitted], "repair")
        check(row["request_bytes"] == 840 and row["header_bytes"] == 1664, "frames")
        check(row["sha256_verified_files"] == row["sha256_verified_payloads"] == 208, "recheck")
        live = [r for r in roles if r != omitted]
        check(len(row["assignment"]) == len(sizes), "length")
        by_role = [0] * 3
        counts = [0] * 3
        for i in order:
            chosen = row["assignment"][i]
            can = [r for r in live if i not in omissions[r]]
            check(chosen == min(can, key=lambda r: by_role[r]), "route")
            by_role[chosen] += sizes[i]
            counts[chosen] += 1
        check([p["role"] for p in row["providers"]] == live, "provider identities")
        for p in row["providers"]:
            r = p["role"]
            check(p["items"] == counts[r] and p["bytes"] == by_role[r], "conservation")
            check(p["reader_exit"] == 0, "provider exit")
        check(sum(by_role) == total and sum(counts) == 208 and by_role[omitted] == 0, "recovery")
        a, b = row["acquisition_ns"], row["readback_repair_ns"]
        check(a > 0 and b > 0, "timer")
        times.append([omitted, round(a / 1e9, 6), round(b / 1e9, 6), round(total * 1e3 / a, 3)])

    other = read("crosscheck.json", "00620660f20e268fd91066adebfc4cfdc396ab4751f3fc68dcf97d1d94ac5d2c")
    left, right = report["original"], report["reassembled"]
    check(report["transfer"] == TRANSFER and len(report["source"]) == 20, "chain of custody")
    check(left["exec"] == other["original_execution_sha256"], "original")
    check(right["exec"] == other["new_execution_sha256"], "reassembled")
    check(not other["same_execution_record"] and left["exec"] != right["exec"], "separate invocations")
    check(other["checks"] == [2, 37, 17] and other["independent_evaluation_examples"] == 0, "scope")
    check(not report["approved"] and report["decision"] == "NO_UPDATE", "disposition")
    check(report["independent_domains"] == 0, "same machine")
    check(len(left["parts"]) == 6 and left["parts"] == right["parts"], "byte identities")
    check(set(report["equal"]) == set(left["parts"]) and all(report["equal"].values()), "equal")
    for record in (left, right):
        stages = record["reports"]
        check([stages[k]["passed"] for k in ("baseline", "adopt", "resume")] == other["checks"], "stages")
        check(stages["baseline"]["checkpoint"] == ROOT, "source model")
        check(record["winner"] in ("race_0", "race_1"), "state path")
    resolved = {k.replace("/race/", "/" + right["winner"] + "/"): v for k, v in right["parts"].items()}
    check(resolved == other["observed_relative_sha256"], "external reader")
    return {"total": total, "chunks": len(sizes), "stored_bytes": sum(run["sizes"]),
            "triples_checked": len(times), "bytes_received": len(times) * total,
            "application_framing_per_trial": 2504, "timings": times,
            "same_checkpoint_checks_per_invocation": sum(other["checks"]),
            "matching_files": len(left["parts"]), "decision": report["decision"],
            "independent_domains": 0, "independent_evaluation_examples": 0}


if __name__ == "__main__":
    print(json.dumps(compute(), indent=2, sort_keys=True))
