"""Positive byte and reader checks with fixed synthetic records, Python standard library."""
from itertools import combinations
from pathlib import Path
import hashlib
import json
import runpy
import struct
import unittest

P = Path(__file__).resolve().parent
W = P.parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, key):
    raw = path.read_bytes()
    if sha(raw) != key:
        raise ValueError(path.name)
    return raw


def load(path, key):
    pinned(path, key)
    return runpy.run_path(str(path))


plan = load(P/"requests412.py","43553bdf0aa1afb94fbbfc51ec8cbbb696fb91419df55081361e7874e15ddd67")
fmt = load(P/"stripe412.py","95fed0f50719885964493bbb2c373f80a9ab7f525cf0e425fdc97b5b762867d9")
reader = load(W/"work408/reader408.py","26b0528b560bd1003ce43ac921d56942700528bafe9ce16ba0f1fbb5f753cb2d")["Reader"]
pins = json.loads(pinned(W/"work408/pins408.json","8a0683c0d8085f00dbd28e442680469096e7feb736ee403e29926f853ad6abbb"))
old = load(W/"work409/stripe409.py","892787e5ce2a32cb11002dd0e5aba465fd02ae8fbb985d59e517b81ea9878776")
orig = pinned(W/"work404/archive404.hrs",pins["expected_sha256"])
ends = [1383,1772,2090,2899]
KEYS = {"compact": plan["COMPACT"], "parallel": plan["KEY"],
        "previous": "2a4001310e1b9142a3909e68f9a026832496e012b7af63cb72e0df473431791a"}
OUT = {"pins": KEYS, "archive_sha256":sha(orig), "layouts":{}, "cases":{}}


def files(name):
    folder = P/name if name != "previous" else W/"work409/bundle"
    idx = pinned(folder/"index.bin",KEYS[name])
    pkgs = {r:(folder/(r+".pkg")).read_bytes() for r in "ABC"}
    module = old if name == "previous" else fmt
    return module["Receiver"](idx, KEYS[name]), idx, pkgs, module["serve"]


def accounting(wire, index):
    indexed = wire + index + 32
    return dict(wire_B=wire, plus_directory_pin_B=indexed, plus_binary_reader_B=indexed+194,
                plus_full_descriptor_B=indexed+len((W/"work408/pins408.json").read_bytes()))


def check_state(test, state, i):
    key = pins["frames"][i]
    test.assertEqual((state.sequence,state.micros), (i+1,key["micros"]))
    for name, data in [("checkpoint",state.frame),("hidden",state.hidden),("visible",state.visible)]:
        test.assertEqual(sha(data),key[name])


class Check(unittest.TestCase):
    def test_layout(self):
        for name in ("compact","parallel"):
            r, idx, pkgs, _ = files(name)
            starts = (0,)+r.cuts[:-1]
            count = len(starts)
            self.assertEqual(fmt["pack"](orig,name),(idx,pkgs))
            self.assertEqual(len(idx),40+98*count)
            self.assertEqual(sum(r.widths),1451)
            self.assertEqual(sum((b-a)%2 for a,b in zip(starts,r.cuts)),3)
            for k,(a,b) in enumerate(zip(starts,r.cuts)):
                part = orig[a:b] + bytes((b-a)%2)
                n = len(part)//2
                delta = int.from_bytes(part[:n],"big") ^ int.from_bytes(part[n:],"big")
                for j,piece in enumerate((part[:n],part[n:],delta.to_bytes(n,"big"))):
                    offset = 40 + count*2 + (k*3+j)*32
                    self.assertEqual(sha(piece), idx[offset:offset+32].hex())
                    pos = 39 + count*2 + sum(r.widths[:k])
                    self.assertEqual(pkgs["ABC"[j]][pos:pos+n],piece)
            OUT["layouts"][name] = dict(ends=r.cuts, half_widths=r.widths,
                index_B=len(idx), ends_table_B=count*2, verified_hashes=count*3,
                all_packages_B=sum(map(len,pkgs.values())), binary_directory_pin_B=32)

    def test_ranges(self):
        for name in ("compact","parallel"):
            for left,right in combinations("ABC",2):
                r, idx, pkg, serve = files(name)
                for role in (left,right):
                    q = r.request(role,(1<<len(r.cuts))-1)
                    r.accept(serve(pkg[role],q),q)
                self.assertEqual(r.full(),orig)
                self.assertEqual(r.read(2899,0),b"")
                for i in r.cuts[:-1]:
                    self.assertEqual(r.read(i-3,7),orig[i-3:i+4])
                self.assertEqual(r.ledger["wire_B"],3066)
            OUT["layouts"][name]["single_batch_each_pair"] = accounting(3066,len(idx))

    def run_case(self, name, policy):
        r, idx, pkg, serve = files(name)
        view = reader.from_receiver(r,pins["size"],pins["expected_sha256"],pins["pin"],pins["frame_sha256"])
        events, retained = [], []
        for i,end in enumerate(ends):
            pending = r.missing(0,end)
            mask = sum(1<<slot for slot,_,_ in pending)
            if policy == "switched":
                requests = plan["ask"](r,i)
            elif policy == "relay_log":
                log = W/"work410/responses"
                requests = {role:(log/(str(i+1)+role+".req")).read_bytes()
                            for role in ("ABC","AC","BC","AB")[i]}
            else:
                # Only two providers used on this cold round. No third-role request.
                roles = ("AB","AC","BC","AB")[i] if policy == "two" else policy
                requests = {role:r.request(role,mask) for role in roles}
            loads = {}
            before = view.current()
            for role, q in requests.items():
                reply = serve(pkg[role],q)
                if policy == "relay_log":
                    self.assertEqual(reply,(log/(str(i+1)+role+".reply")).read_bytes())
                accepted = r.accept(reply,q)
                self.assertEqual(accepted["new_share_B"],accepted["payload_B"])
                loads[role] = len(reply)-41
                self.assertIs(view.current(),before)
            self.assertEqual(r.read(0,end),orig[:end])
            self.assertEqual(r.missing(0,end),[])
            self.assertEqual(bool(r.missing(0,r.size)),i<3)
            self.assertFalse(view.complete)
            state = view.switch(i+1)
            self.assertIs(view.current(),state)
            retained.append(state)
            for j,held in enumerate(retained):
                check_state(self, held, j)
            self.assertEqual(state.read_bytes,end-(0 if not i else ends[i-1]))
            events.append(dict(payload_by_role_B=loads, step_wire_B=sum(loads.values())+82*len(loads),
                               prefix_sha256=sha(orig[:end]), cumulative=r.ledger.copy(),
                               accounted=accounting(r.ledger["wire_B"],len(idx))))
        self.assertEqual(view.verify_all(),sha(orig))
        self.assertTrue(view.complete)
        self.assertEqual(r.ledger["wire_B"],sum(d["step_wire_B"] for d in events))
        self.assertEqual(r.ledger["new_share_B"],r.ledger["payload_B"])
        charge = r.ledger.copy()
        for seq in (2,4):
            check_state(self,view.switch(seq),seq-1)
        self.assertEqual(r.ledger,charge)
        OUT["cases"][name+"_"+policy] = events
        return events

    def test_prior_relay_receipts(self):
        row = self.run_case("previous","relay_log")
        ref = json.loads(pinned(W/"work410/responses/run410.json",
               "dbf5565531870ad20b01c5e0186550bc6ace1c531a9f1bf76f8e637b6c330d1a"))
        self.assertEqual([e["cumulative"] for e in row],[e["cumulative"] for e in ref["steps"]])
        self.assertEqual([e["step_wire_B"] for e in row],[1638,628,512,860])

    def test_cross_role(self):
        events = self.run_case("parallel","switched")
        self.assertEqual([e["step_wire_B"] for e in events],[1630,554,482,974])
        self.assertEqual(list(events[0]["payload_by_role_B"].values()),[462,461,461])
        events = self.run_case("compact","switched")
        self.assertEqual([e["step_wire_B"] for e in events],[1548,554,482,974])

    def test_two_only(self):
        for name in KEYS:
            for policy in ("two","AB"):
                events = self.run_case(name,policy)
                self.assertEqual(events[-1]["cumulative"]["wire_B"],3556 if name=="previous" else 3558)
                if policy == "AB":
                    self.assertTrue(all(set(row["payload_by_role_B"]) == {"A","B"} for row in events))


if __name__ == "__main__":
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Check))
    if not result.wasSuccessful():
        raise SystemExit(1)
    OUT.update(tests=result.testsRun, switch_runs=len(OUT["cases"]),
               step_receipts=4*len(OUT["cases"]), views=6*len(OUT["cases"]))
    print(json.dumps(OUT,sort_keys=True,indent=2))
