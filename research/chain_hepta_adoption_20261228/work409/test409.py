"""Positive local checks. No H tools, network, clock claims or model calculation."""
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import runpy
import struct
import unittest

HERE = Path(__file__).resolve().parent
PACKAGE = HERE / "bundle"
PIN = "2a4001310e1b9142a3909e68f9a026832496e012b7af63cb72e0df473431791a"
ORIGIN = "56462b74c26ca0c743c659c6f23aa8470e81aa5fdcce102b83d701d8e936e826"
SCRIPT = HERE / "stripe409.py"
if sha256(SCRIPT.read_bytes()).hexdigest() != "892787e5ce2a32cb11002dd0e5aba465fd02ae8fbb985d59e517b81ea9878776":
    raise ValueError("module identity")
M = runpy.run_path(str(SCRIPT))
INDEX = (PACKAGE / "index.bin").read_bytes()
ROLES = {k: (PACKAGE / (k+".pkg")).read_bytes() for k in "ABC"}
ALL = (1 << 25)-1
# Independent direct interleave of the two systematic roles. Verify against original pin.
HALVES = {k: [v[37+j*58:37+(j+1)*58] for j in range(25)] for k,v in ROLES.items()}
RAW = b"".join(a+b for a,b in zip(HALVES["A"],HALVES["B"]))[:-1]
if sha256(RAW).hexdigest() != ORIGIN:
    raise ValueError("original archive")
RECORD = {"archive_sha256": ORIGIN, "directory_sha256": PIN,
          "script_sha256": sha256(SCRIPT.read_bytes()).hexdigest()}


class TestArchive(unittest.TestCase):
    def receiver(self):
        r = M["Receiver"](INDEX, PIN)
        self.assertEqual((r.size,r.total_sha256), (2899,ORIGIN))
        return r

    def send(self, r, role, mask):
        query = r.request(role, mask)
        self.assertEqual(query, struct.pack(">4s32scI",b"HSQ1",bytes.fromhex(PIN),role.encode(),mask))
        response = M["serve"](ROLES[role],query)
        parts = [row for i,row in enumerate(HALVES[role]) if mask & (1<<i)]
        self.assertEqual(response, b"HSR1"+query[4:]+b"".join(parts))
        report = r.accept(response, query)
        self.assertEqual(report["wire_B"], 82 + 58*len(parts))
        return report

    def test_directory_and_all_parts(self):
        self.assertEqual(M["pack"](RAW), (INDEX,ROLES))
        self.assertEqual(len(INDEX),2440)
        self.assertEqual(sha256(INDEX).hexdigest(),PIN)
        self.assertEqual(HALVES["B"][-1][-1],0)
        for i in range(25):
            self.assertEqual(int.from_bytes(HALVES["A"][i],"big") ^ int.from_bytes(HALVES["B"][i],"big"),
                             int.from_bytes(HALVES["C"][i],"big"))
            for j,k in enumerate("ABC"):
                pos = 40+32*(3*i+j)
                self.assertEqual(sha256(HALVES[k][i]).digest(),INDEX[pos:pos+32])
        RECORD["layout"] = dict(original_B=len(RAW), pad_B=1, stripes=25, matched_digests=75,
                                index_B=len(INDEX), external_pin_B=32, packages_B=sum(map(len,ROLES.values())),
                                package_sha256={r:sha256(d).hexdigest() for r,d in ROLES.items()})

    def test_all_pairs(self):
        pairs = {}
        for first, second in combinations("ABC", 2):
            r = self.receiver()
            self.send(r, first, ALL)
            self.assertEqual(r.missing(0,2899), [(i,7 ^ (1<<"ABC".index(first)),1) for i in range(25)])
            self.send(r, second, ALL)
            self.assertEqual(r.full(),RAW)
            self.assertEqual(r.read(2899,0),b"")
            self.assertEqual(r.read(2898,1),RAW[-1:])
            for k in range(116,2899,116):
                self.assertEqual(r.read(k-3,7),RAW[k-3:k+4])
            self.assertEqual(r.ledger,dict(batches=2,request_B=82,response_B=2982,payload_B=2900,
                                           new_share_B=2900,wire_B=3064))
            pairs[first+second] = dict(r.ledger)
        RECORD["pairs"] = pairs
        RECORD["cross_boundary_reads"] = 3*24

    def test_incremental(self):
        r = self.receiver()
        with self.assertRaises(M["Need"]) as caught:
            r.read(0,922)
        self.assertEqual(caught.exception.args,(0,922))
        self.assertEqual(r.missing(0,922),[(i,7,2) for i in range(8)])
        self.send(r,"A",255)
        self.send(r,"B",7)
        self.assertEqual(r.missing(0,922,live=6),[(i,6,1) for i in range(3,8)])
        self.send(r,"C",248)
        self.assertEqual(r.read(0,922),RAW[:922])
        self.assertEqual(struct.unpack_from(">IIII",r.read(906,16)), (0,461,850,1168))
        history = [dict(r.ledger)]
        self.assertEqual(r.missing(922,461),[(i,7,2)for i in range(8,12)])
        for k in "AC":
            self.send(r,k,0xf00)
        self.assertEqual(r.read(922,461),RAW[922:1383])
        self.assertEqual(r.missing(0,1383),[])
        history.append(dict(r.ledger))
        self.assertEqual(r.missing(0,2899),[(i,7,2)for i in range(12,25)])
        for k in "BC":
            self.send(r,k,ALL ^ 0xfff)
        self.assertEqual(r.full(), RAW)
        history.append(dict(r.ledger))
        self.assertEqual([p["wire_B"] for p in history],[1174,1802,3474])
        self.assertEqual(r.missing(0,2899,live=0),[])
        self.assertEqual(r.read(0,1383),RAW[:1383])
        self.assertEqual(history[-1], r.ledger)
        RECORD["cumulative_ranges"] = history

    def test_role_files(self):
        # Separate directories for receiver and each role. Reopen only frames at destination.
        with TemporaryDirectory(dir=HERE) as name:
            root = Path(name)
            index = root/"index.bin"
            index.write_bytes(INDEX)
            pairs = []
            for k in "BC":
                d = root/k
                d.mkdir()
                pkg,query,out = d/"share.pkg",d/"q",d/"r"
                pkg.write_bytes(ROLES[k])
                M["cli"](["request",str(index),PIN,k,"0x1000000",str(query)])
                result = M["cli"](["serve",str(pkg),str(query),str(out)])
                self.assertEqual(sorted(x.name for x in d.iterdir()),["q","r","share.pkg"])
                self.assertEqual(result["wire_B"],140)
                pairs.extend([str(query),str(out)])
            output = root/"out"
            recv = M["cli"](["receive",str(index),PIN,"2898","1",str(output)]+pairs)
            self.assertEqual(output.read_bytes(),RAW[-1:])
            self.assertEqual(recv["ledger"]["wire_B"],280)
            RECORD["tail_only"] = recv["ledger"]


if __name__ == "__main__":
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(TestArchive))
    if not result.wasSuccessful():
        raise SystemExit(1)
    print(json.dumps(dict(tests=result.testsRun, **RECORD),sort_keys=True,indent=2))
