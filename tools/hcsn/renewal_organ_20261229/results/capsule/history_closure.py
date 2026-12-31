"""Verify coverage of the frozen post-36 bit positions, optionally checking catalog IDs.
The default mode does not need or reconstruct repository paths or raw objects.
"""
import argparse, base64, collections, hashlib, json, pathlib, struct, zlib

ROOT = pathlib.Path(__file__).resolve().parent
FINAL = 53
FINAL_SHA = "00ee83c2838ad7df8ec6b026762dfa471e28c6f7b36b17cc8f6d9d1322ecbf4a"
SIZE = 44762
ENTRY = struct.Struct(">HI32s")
FAMILIES = {"I":"identity", "J":"json_structure", "L":"json_lines", "G":"gzip_checked", "Z":"zip_checked"}


def check(ok, reason="verification"):
    if not ok:
        raise ValueError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(b):
    return hashlib.sha1(("blob %d\0" % len(b)).encode()+b).hexdigest()


def compact(rows):
    return sha(json.dumps(rows, separators=(",", ":")).encode())


def witness(r):
    c = zlib.decompressobj()
    payload = c.decompress(base64.b64decode(r["witness_zlib_base64"], validate=True), 1899*ENTRY.size+1)
    check(c.eof and not c.unused_data and not c.unconsumed_tail)
    check(sha(payload) == r["record_content_sha256"])
    w = list(ENTRY.iter_unpack(payload))
    check(len(w) == r["added"] > 0 and sum(n for _,n,_ in w) == r["bytes_new"])
    check([i for i,_,_ in w] == sorted({i for i,_,_ in w}))
    return w


def verify(documents, ids=None, source=None):
    raw = documents[36]
    check(git(raw) == "5eaeb7f6b4dfd8c3f8efd1772580fe794803aeee")
    root = json.loads(raw)
    remaining = int(root["remaining_zero_based_ledger_hex"],16)
    check(remaining.bit_length() <= SIZE and remaining.bit_count() == 1899)
    initial = remaining
    running = root["levels_since_phase31"].copy()
    families = collections.Counter()
    total = count = recovered = 0
    if ids is not None:
        check(sha(ids) == "64e079da337797749bebae7d3b07489f200f3aeb0819cf8333217cb7910c4259")
        ids = [ids[i:i+20].hex() for i in range(0,len(ids),20)]
        check(len(ids) == SIZE and ids == sorted(set(ids)))
        check(compact([s for i,s in enumerate(ids) if initial>>i&1]) == root["remaining_ids_sha256"])
    for k in range(37,FINAL+1):
        r = json.loads(documents[k])
        check(r["prior_sha256"] == sha(raw) and r["prior"] == SIZE-remaining.bit_count())
        for key in ("ledger_sha256", "primary_oid_path_tip_sha256"):
            check(root[key] == r[key])
        w = witness(r)
        if k == 37:
            check(r["evidence"] == {"basis_shared":3,"archived_scores":18})
            levels = "N"*len(w)
        else:
            levels = r["entry_codes"]
            check(collections.Counter(FAMILIES[t] for t in levels) == r["evidence"])
        check(len(w) == len(levels) == sum(r["evidence"].values()))
        families.update(r["evidence"])
        buckets = {"identity_only":[], "structural":[], "numerical":[]}
        for (i,n,digest), code in zip(w, levels):
            check(i < SIZE and remaining>>i&1, "duplicate or out-of-scope position")
            remaining ^= 1<<i
            name = {"I":"identity_only", "N":"numerical"}.get(code,"structural")
            buckets[name].append(i)
            running[name] += 1
            count += 1
            total += n
            if i == 21125:
                check(k == 48 and code == "I" and n == 40)
                check(digest.hex() == "ed5004e0117bf185d43016f3870f38195f8d47695811bcb902b213e6f4d4679d")
                if source is not None:
                    info = source["target"]
                    check(info["i"] == i and info["n"] == n and info["sha"] == digest.hex())
                    check(source["method"] == "reconstructed_prefix_not_direct_fetch")
                    if ids is not None:
                        for key in ("target","donor","manifest"):
                            v = source[key]
                            check(ids[v["i"]] == v["oid"])
                recovered += 1
        raw = documents[k]
        check(r["levels_since_phase31"] == running)
        check(int(r["remaining_zero_based_ledger_hex"],16) == remaining)
        check(r["remaining"] == remaining.bit_count() and r["covered"] == SIZE-r["remaining"])
        check(sum(running.values()) == r["covered"])
        if ids is not None:
            check(r["added_ids_sha256"] == compact([ids[i] for i,_,_ in w]))
            for name, ix in buckets.items():
                field = "object_only" if name == "identity_only" else name
                if ix or field + "_ids_sha256" in r:
                    check(r[field+"_ids_sha256"] == compact([ids[i] for i in ix]))
            check(compact([s for i,s in enumerate(ids) if remaining>>i&1]) == r["remaining_ids_sha256"])
            check(compact([s for i,s in enumerate(ids) if not (remaining>>i&1)]) == r["covered_ids_sha256"])
    check(sha(raw) == FINAL_SHA)
    check(count == 1899 and recovered == 1 and not remaining)
    check(r["remaining_ids_sha256"] == compact([]))
    check(r["covered_ids_sha256"] == "7e400a2ac2bf6d489c545154fc828abbec174e8879431f57c10005510199b3b2")
    return dict(through_phase=FINAL, frozen_positions=SIZE, residual_positions=0,
                post36_objects=count, post36_bytes=total, direct=count-recovered,
                reconstructed=recovered, levels=running, post36_evidence=dict(families),
                ordered_ids_rechecked=ids is not None, raw_objects_rechecked=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ordered_ids", type=pathlib.Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    data = {k:(ROOT/("history_receipts_%d.json"%k)).read_bytes() for k in range(36,FINAL+1)}
    source = json.loads((ROOT / "history_recovery_21125.json").read_bytes())
    ids = args.ordered_ids.read_bytes() if args.ordered_ids else None
    report = verify(data, ids, source)
    if args.self_test:
        rejected = []
        def negative(name, index, key, value):
            docs = data.copy()
            record = json.loads(docs[index])
            record[key] = value
            docs[index] = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
            try:
                verify(docs, None, source)
            except (ValueError, zlib.error):
                rejected.append(name)
            else:
                raise ValueError("accepted " + name)
        negative("count", 38, "covered", 44762)
        negative("mask", 39, "remaining_zero_based_ledger_hex", "0")
        negative("class", 40, "entry_codes", "I"*220)
        negative("witness", 48, "witness_zlib_base64", "eJwDAAAAAAE=")
        negative("prior", FINAL, "prior_sha256", "0"*64)
        report["rejected"] = rejected
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
