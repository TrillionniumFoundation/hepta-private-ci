"""Independent, later 4,096-case panel. No protocol callback during generation."""
from hashlib import sha256
import json
import sys

from peer_fixture import HERE,collect
from ticket_env import body,need,runtime,scenario


def fresh(api,path):
    old = json.loads((HERE/"peer_data.json").read_bytes())
    data = collect(api,path,start=90000)
    need(data["book"]==old["book"] and data["basis"]==old["basis"],"dictionary")
    a,b = data["rows"],old["rows"]
    need(a["final"]==b["final"] and a["groups"]==b["groups"],"terminal")
    def keys(first):
        return [scenario("dev",first+i).public_key() for i in range(4096)]
    u,v = keys(70000),keys(90000)
    need(len(set(u+v))==8192,"overlap")
    need(sha256(body(u)).hexdigest()==b["input"] and sha256(body(v)).hexdigest()==a["input"],"cases")
    return data


if __name__=="__main__":
    print(body(fresh(runtime(sys.argv[1]),sys.argv[2])).decode())
