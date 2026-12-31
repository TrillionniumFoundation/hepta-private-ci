"""Check fresh public receipts against sealed numerical and member evidence.
Only cumulative transport counters may differ if predeclared groups were retried.
"""
import argparse, copy, hashlib, json, pathlib, runpy

ROOT = pathlib.Path(__file__).resolve().parent
CHECKER = "7cfa7bffbd820f9f4fc3952539e445ff99ddddc062ec5541ee26eb52c37bdff6"
FIELDS = ("requests","transfer_errors","requested_bytes","received_bytes")


def check(x):
    if not x:
        raise ValueError("public replay")


def normalized(x):
    x = copy.deepcopy(x)
    h = x["source"]
    check(0<=h["transfer_errors"]<h["requests"]<=180)
    check(20<=h["requests"]-h["transfer_errors"])
    check(0<x["member_request_bytes"]<=h["received_bytes"]<=h["requested_bytes"]<48*1024**2)
    for key in FIELDS:
        del h[key]
    check(h["tail_and_member_checks"] and not h["physical_archive_digests_verified"])
    return x


def verify(directory):
    p = ROOT/"history_av_check.py"
    check(hashlib.sha256(p.read_bytes()).hexdigest()==CHECKER)
    lib = runpy.run_path(str(p))
    expected = lib["report"]()
    samples = []
    for i,digest in enumerate(lib["PUBLIC"]):
        name = "history_av_public_%d.json"%i
        stored = lib["sealed"](name,digest)
        candidate = directory/name
        check(candidate.is_file() and not candidate.is_symlink() and candidate.stat().st_size<4096)
        actual = json.loads(candidate.read_bytes())
        check(normalized(actual)==normalized(stored))
        samples.append(actual["summary"])
    check(lib["merge"](samples,True)==expected["public"])
    # Detect changes to the material and outcome, independent of transport metadata.
    bad = copy.deepcopy(actual)
    bad["source"]["ordered_member_digest"] = "0"*64
    check(normalized(bad)!=normalized(actual))
    bad = copy.deepcopy(actual)
    bad["summary"]["sums"]["match"] += .5
    check(normalized(bad)!=normalized(actual))
    return dict(groups=len(samples),actors=sum(g["n"] for g in samples),same_results=True,
                same_ordered_member_digests=True,rejected_controls=2)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=pathlib.Path)
    args = p.parse_args()
    print(json.dumps(verify(args.directory),sort_keys=True))
