from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from route_conductor import prepare
from route_endpoint import apply
from route_worker import canonical,participants


class Engine(unittest.TestCase):
    def test_all_hops(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            ids = []
            owners = []
            for i in range(4):
                part = canonical([[[[[j,i+1]],j%2]] for j in (0,1)])
                ids.append(sha256(part).hexdigest())
                (root/f"{i}.bin").write_bytes(part)
                owner = root/f"owner{i}"
                owner.mkdir(mode=0o700)
                (owner/"shard.bin").write_bytes(part)
                owners.append(owner)
            meta = dict(run=participants(ids),ids=ids)
            (root/"public.json").write_bytes(canonical(meta))
            for phase in range(1,5):
                prepare(root,root,phase)
                for rank,owner in enumerate(owners):
                    b = (root/f"request-{phase}-{rank}.json").read_bytes()
                    log = StringIO()
                    with redirect_stderr(log):
                        self.assertEqual(apply(owner,rank,meta,b,True),b"stored")
                        received = apply(owner,rank,meta,b,False)
                    a,c = [json.loads(s) for s in log.getvalue().splitlines()]
                    self.assertEqual([a[0],c[0]],[False,True])
                    self.assertEqual(a[1:],c[1:])
                    self.assertEqual(c[2],sha256(received).hexdigest())
                    (root/f"reply-{phase}-{rank}.json").write_bytes(received)
                    if phase==4:
                        r = json.loads(received)
                        self.assertEqual(len(r["per"]),15)
                        self.assertEqual(r["pooled"]["mean1"],r["pooled"]["last"])
                        self.assertEqual((r["positions"],r["positive"]),(2,1))

    def test_public_local(self):
        root = Path(__file__).resolve().parent
        d = json.loads((root/"route_results.json").read_bytes())
        self.assertEqual(len(d["hashes"]),40)
        self.assertEqual(d["local"],dict(cold=40,withdrawals=72,survivors=12))
        self.assertEqual(set(d["hashes"]),{p for row in d["results"] for p in row["per"]})
        self.assertEqual(d["summary"]["last"],d["summary"]["mean1"])
        self.assertEqual(sum(len(s["per"]) for s in d["results"]),60)
        v = json.loads((root/"route_receipts.json").read_bytes())["transport"]
        self.assertEqual(v["packet_manifest"],sha256(canonical(d["hashes"])).hexdigest())
        for path,digest in v["sources"].items():
            self.assertEqual(sha256((root/path).read_bytes()).hexdigest(),digest)
