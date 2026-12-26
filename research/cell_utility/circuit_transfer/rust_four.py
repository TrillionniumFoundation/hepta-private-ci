"""Require equality of the cross-platform replay using a temporary registry."""
from hashlib import sha256
import json

from rust_compare import HERE,LOCK,require,verify,audit as verify_linux
from rust_offline import registry_members

MISSING=("libc-0.2.186.crate","serde-1.0.229.crate","serde_core-1.0.229.crate",
         "serde_derive-1.0.229.crate","syn-3.0.3.crate","version_check-0.9.5.crate")


def validate(record,expected):
    require(record["role"]==2,"role")
    elapsed=verify(record,expected)
    registry=record["worker"]["registry"]
    require(registry==dict(vendored=24,missing=[],staged=list(MISSING),lock_manifest=LOCK),"registry")
    return elapsed


def audit():
    def read(path):
        return json.loads((HERE/path).read_bytes())
    src=(HERE/"rust_reduced.lock").read_bytes()
    require(sha256(src).hexdigest()==LOCK,"lock")
    pins={k+"-"+v+".crate":s for k,v,s in registry_members(src.decode())}
    require(len(pins)==24 and set(MISSING)<=set(pins),"packages")
    truth=read("rust_expected.json")
    base=verify_linux(read("rust_replay.json"),truth,(HERE/"bridge_native.json").read_bytes())
    require(base==read("rust_comparison.json"),"other runs")
    mac,=read("rust_mac.json")
    timing=validate(mac,truth["expected"])
    return dict(checked=truth["expected"],distinct_roles=4,distinct_control_organizations_verified=0,
                additional_elapsed_ns_including_build=timing,temporary_sources={k:pins[k] for k in MISSING},
                independent_consensus=False,promotion=False)


if __name__=="__main__":
    print(json.dumps(audit(),indent=2,sort_keys=True))
