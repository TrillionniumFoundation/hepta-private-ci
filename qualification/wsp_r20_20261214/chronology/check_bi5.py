"""Cross-check historical BI5 reconstruction, exclusively on pre-LOCK dates."""
from argparse import ArgumentParser
from decimal import Decimal
import gzip
from hashlib import sha256
import json
import lzma
from pathlib import Path

import bi5_r13 as b
from bi5_r13 import np, require

PINS = {
    "R13/control/sample.npz": "d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a",
    "WSP12/hold/inputs.gz": "d612f4517814a0f435da977f2cb675b2f95849d57dd0b75be860d02310755deb",
    "WSP12/hold/public_tick_contract.py": "55917dd1a1f158b9ef927d70b0c9f1f9d8d7065eddba0cf01f2307df7ad7a24d",
    "WSP12/hold/model.py": "9616ac10aa71e832e8c23c55e8f2d693f95d6a5b862df4b8f4f902dc6590cc03",
    "WSP12/hold/driver.py": "73253662813962cb9244ab5133c25a56fc7c6793dd4c9b73b48d50bbadd57eb3",
    "WSP12/quality/ingest.py": "c897acd185a8c744f5593e02749162352cc3a3c438b2ec86cce4200f79fd5ac3",
    "WSP12/quality/panel.npz": "4c7a16808ab17537bcae296efbd4594e958de9027b647f5ead454b82b024cef6",
    "WSP12/quality/holdout/evaluate_extra.py": "78f9a5b9a904a1b23798dc83b2e16ad5d665ade3de69da5f371dd3aa8649c387",
    "R13/control/extract.py": "c970526380f2718fcc758b58f2aa715b3800a3ebfe7c45caa2093ccdeed88a98",
}
KEYS = ("t", "ix", "age", "code", "post", "cost", "pay")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(x, clock):
    return {k: x[clock + "_" + k] for k in KEYS}


def restrict(p, times):
    hit = np.isin(p["t"], times)
    valid = hit[p["ix"]]
    out = {k: v[hit] if k in ("t", "pay") else v[valid] for k, v in p.items()}
    out["ix"] = (hit.cumsum()-1)[out["ix"]]
    require(np.array_equal(out["t"], times), "missing or reordered clock")
    return out


def compare(got, ref, times):
    got, ref = restrict(got, times), restrict(ref, times)
    differs = {}
    for k, v in got.items():
        require(v.shape == ref[k].shape and v.dtype == ref[k].dtype, k + ": schema mismatch")
        if not np.array_equal(v, ref[k], equal_nan=True):
            require(k in ("post", "cost"), k + ": different values")
            err = float(np.max(np.abs(v-ref[k])))
            require(err <= 1e-10, k + ": mismatch above tolerance")
            differs[k] = {"max_abs": err, "different_elements": int(np.sum(v != ref[k]))}
    res = dict(slots=len(got["t"]), states=len(got["ix"]), numeric_differences=differs)
    if "pay" in got:
        res["missing_payments_on_valid_states"] = np.isnan(
            got["pay"][got["ix"], :, 0]).sum(0).tolist()
    return res


def history_only(arch, ref):
    fields = ("t", "ix", "age", "code", "post", "cost")
    data = {k: [] for k in fields}
    for block in arch["days"]:
        day = int(np.datetime64(block["day"], "ms").astype(int))
        t0 = day + block["start_hour"] * b.HOUR + 450000
        for j, slot in enumerate(block["slots"]):
            q = t0+j*900000
            data["t"].append(q)
            if not slot:
                continue
            st = slot["state"]
            path = [(st["anchor_ms"] + t, int(Decimal(x)*100000), int(Decimal(y)*100000))
                    for t, x, y in st["quotes"]]
            require(len(path) == 24 and path[-1][0] == st["anchor_ms"] <= q, "A causality")
            values = (len(data["t"])-1, q-path[-1][0], *b.features(path))
            for key, value in zip(fields[1:], values):
                data[key].append(value)
    got = {k: np.asarray(v) for k, v in data.items()}
    return compare(got, {k: ref[k] for k in fields}, ref["t"])


def historical(root, sample, arch):
    ticks = root/"Hepta_WSP_Pocket4_20261210/run/ticks"
    ref = read(sample, "A")
    records = {}
    for day in ("2026-11-24", "2026-11-25", "2026-11-26"):
        panels, audit = b.build(ticks, day, partial=True)
        matched = []
        for key, hour in audit["hours"].items():
            name = f"{day}-{int(key):02}.bi5"
            if name in arch["files"]:
                src = arch["files"][name]
                require((src["sha"], src["n"], src["size"]) ==
                        (hour["sha256"], hour["records"], hour["bytes"]), "file provenance")
                matched.append(int(key))
        p = panels["A"]
        times = p["t"][np.isin(p["t"] // b.HOUR % 24, matched)]
        require(len(times) == len(matched)*4, "A overlap")
        records[day] = compare(p, ref, times)
    require(sum(r["slots"] for r in records.values()) == 88, "A support")
    return records


def lineage(archive, sample):
    out = {}
    for name in "YWXZ":
        ref = read(sample, name)
        got = {k: archive[name+"_"+("id" if k == "ix" else k)] for k in KEYS}
        got["cost"] = got["cost"] - .1
        got["code"] = got["code"] % 4
        out[name] = compare(got, ref, ref["t"])
    return out


def receipt_check(receipt, previous, sample):
    require(receipt["utc"] == "2026-12-11" and receipt["lag_ms"] == list(b.LAGS), "date/lag")
    require(not receipt["missing_hours"], "missing reference hours")
    require(receipt["source_sha256"] == digest(Path(b.__file__)), "different BI5 builder")
    pin = previous/"Hepta_WSP_927_Checkpoint_20261211/r2_pocket/inputs.json"
    require(digest(pin) == "95b54bcf5809bc48f6dcecab1030d90216de6ae0dbd47e40af7f2911f8f52f8c",
            "R2 provenance")
    for name, meta in json.loads(pin.read_bytes())["files"].items():
        hour = str(int(name[-6:-4]))
        got = receipt["hours"][hour]
        require((meta["sha"], meta["size"], meta["n"]) ==
                (got["sha256"], got["bytes"], got["records"]), "R2 mismatch")
    result = {"R2_matching_hours": 3, "exact_panel_digests": {}}
    for name in "YWXZ":
        ref = read(sample, name)
        t = ref["t"]
        p = restrict(ref, t[t.astype("datetime64[ms]").astype("datetime64[D]") ==
                            np.datetime64("2026-12-11")])
        pay = p.pop("pay")
        inp = sha256(b"".join(p[k].tobytes() for k in sorted(p))).hexdigest()
        got = receipt["panels"][name]
        result["exact_panel_digests"][name] = {
            "inputs": inp == got["inputs_sha256"],
            "pay": sha256(pay.tobytes()).hexdigest() == got["pay_sha256"]}
    return result


def synthetic():
    q = 600000
    causal = [(q+i*10000, 100000+i, 100002+i) for i in range(-23, 1)]
    clean = [(q+1+10000*k, 100001+k, 100003+k) for k in range(31)]
    altered = clean[:15] + [(q+150001, 0, 0)] + clean[16:]
    def run(suffix):
        g = causal + suffix
        ts = [x[0] for x in g]
        return b.inputs(g, ts, [q])[0], b.payment(g, ts, q, 1)
    a, gross = run(clean)
    require(gross == (600000/200004, 40000/200004), "gross/cost denominator")
    for suffix, expected in (([], "entry_wait"), (clean[:-1], "exit_wait"),
                             (altered, "path_gap_or_conflict"),
                             (clean[:15] + clean[19:], "path_gap_or_conflict")):
        c, result = run(suffix)
        require(result == expected and all(np.array_equal(a[k], c[k]) for k in a),
                "future changed an input, or missing outcome interpolated")
    rows = [(0, 3, 2, 0., 0.), (0, 3, 2, 1., 1.),
            (500, 3, 2, 1., 1.), (500, 4, 3, 1., 1.)]
    raw = lzma.compress(b"".join(b.RECORD.pack(*r) for r in rows))
    groups, _ = b.decode(raw, 0)
    require(groups == [(0, 2, 3), (500, 0, 0)], "volume, duplicate or conflict")
    bad = [raw+raw, raw[:-1], lzma.compress(b"x"), lzma.compress(b.RECORD.pack(1,1,2,1.,1.))]
    for r in bad:
        try:
            b.decode(r, 0)
        except (ValueError, lzma.LZMAError):
            continue
        raise ValueError("accepted malformed BI5")
    return dict(future_mutations_passed=4, malformed_rejected=len(bad),
                duplicate_and_conflict_passed=True, zero_volume_passed=True)


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("previous", type=Path)
    ap.add_argument("--panel11", type=Path, help="private bi5_r13 output for 2026-12-11")
    ap.add_argument("--receipt11", type=Path, help="JSON from bi5_r13 stdout for 2026-12-11")
    args = ap.parse_args()
    root = args.previous/"Hepta_WSP_R14_Evidence"
    for name, expected in PINS.items():
        require(digest(root/name) == expected, name)
    sample = np.load(root/"R13/control/sample.npz", allow_pickle=False)
    arch = json.loads(gzip.decompress((root/"WSP12/hold/inputs.gz").read_bytes()))
    result = dict(decoder_sha256=digest(Path(b.__file__)), sample_sha256=PINS["R13/control/sample.npz"],
                  checks=synthetic(), A_inputs=history_only(arch, read(sample, "A")),
                  A_BI5=historical(args.previous, sample, arch),
                  R12_to_R13=lineage(np.load(root/"WSP12/quality/panel.npz"), sample))
    if args.receipt11:
        receipt = json.loads(args.receipt11.read_bytes())
        result["dec11_receipt"] = receipt_check(receipt, args.previous, sample)
        if args.panel11:
            require(receipt["npz_sha256"] == digest(args.panel11), "private panel mismatch")
        else:
            require(all(all(flags.values()) for flags in
                        result["dec11_receipt"]["exact_panel_digests"].values()),
                    "digest differs, supply private panel11 to quantify")
    if args.panel11:
        panel = np.load(args.panel11, allow_pickle=False)
        records = {}
        for name in "YWXZ":
            ref = read(sample, name)
            t = ref["t"]
            times = t[t.astype("datetime64[ms]").astype("datetime64[D]") == np.datetime64("2026-12-11")]
            require(np.array_equal(panel[name+"_t"], times), "wrong reference day")
            records[name] = compare(read(panel, name), ref, times)
        result.update(dec11=records, dec11_npz_sha256=digest(args.panel11))
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
