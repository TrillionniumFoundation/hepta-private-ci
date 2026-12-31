"""Small adversarial cases exercise failure modes of the independent checker."""
from pathlib import Path
import copy
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import Audit, check
from frozen import ROOT, tasks, get, data, json


def reject(fun):
    try:
        fun()
    except ValueError:
        return
    raise RuntimeError("tamper passed")


def main():
    source = json.loads((ROOT / "CAPPED.json").read_bytes())["cases"]
    base = json.loads((ROOT / "EDITS.json").read_bytes())["cases"]
    for name, p in tasks():
        a = Audit(p)
        key = "lock24_trim"
        v = source[name][key]
        r = a.verify(key, v)[0]
        check(r["valid_with_budget"] and r["locked_24_bytes"])
        negative = copy.deepcopy(v)
        negative["dual"][0][1] = "-0x1.0p-3"
        reject(lambda: a.verify(key, negative))
        signed_zero = copy.deepcopy(v)
        w = get(v["stored"], "<f4").reshape(2, 60).copy()
        check(w[0, 1] == 0)
        w[0, 1] *= -1
        signed_zero["stored"] = data(w)
        reject(lambda: a.verify(key, signed_zero))
        bad = copy.deepcopy(v)
        bad["stored"]["sha"] = "0"*64
        reject(lambda: a.verify(key, bad))
        # Verify that correct signs alone cannot grant a certificate.
        t = "lock24_all_1.0"
        u = a.verify(t, base[name]["variants"][t])[0]
        check(u["repair_wrong"] == u["old_sign_flip"] == 0 and not u["valid_with_budget"])
        rank = copy.deepcopy(base[name]["audit"]["lock24"])
        rank["old346_rank"]["minor"][1][0] = rank["old346_rank"]["minor"][0][0]
        reject(lambda: a.drift(24, rank))
        print(name, "valid, negative dual, signed zero, digest, signs, repeated rank row", flush=True)


if __name__ == "__main__":
    main()
