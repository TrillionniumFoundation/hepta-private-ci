"""Prepare a public input batch without labels, references or locale tags."""
from pathlib import Path
import sys
from suffix_inputs import body,sha,check
from suffix_merge import arrivals_from
from suffix_remote import seal
from suffix_repeat import remainder


def build(archive,folder,*paths):
    plan,meta,first,other = remainder(archive,folder)
    lang,scenarios,x = other
    check(meta["extra_sha256"]=="65370a20aed57eb5596d29ef4eeec492120eb9df924d0b4a46cce5bf2982949c"
          and len(x)==5817,"replication panel")
    # Fixed permutation hides the three-row grouping from the source program.
    permutation = sorted(range(len(x)),key=lambda i:sha(("batch/"+str(i)).encode()))
    codes = x[permutation,:8].astype("u1").tobytes()
    versions = [r["records"][-1]["state"] for r,buf in arrivals_from(paths).values()]
    query = seal(dict(round=1,states=versions,count=len(x)),codes)
    return query,permutation


if __name__=="__main__":
    request,indices = build(*sys.argv[1:])
    with Path("batch").open("xb") as f:
        f.write(request)
    with Path("order.json").open("xb") as f:
        f.write(body(indices))
    sys.stdout.buffer.write(body(dict(bytes=len(request),sha256=sha(request),order=sha(body(indices)))))
