"""Locally replay the recorded data frames under all contiguous page groupings."""
import hashlib
import json
from itertools import combinations, product
from pathlib import Path
import runpy
import unittest

P = Path(__file__).resolve().parent
INPUT = P.parent / "work414"
D = INPUT / "responses"
OLD = "bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785"
ROOT = "8eaf1c342faa9a89acca2699e956799c8dba988604656a46e6609437cf4ba3be"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path,expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError(path.name)
    return data


def module(path,expected):
    source(path,expected)
    return runpy.run_path(str(path))


m = module(P/"page417.py","48e3b9538aeefb7a429af4a74b09fc8dd88b7f1ef80d28d6172a2207140457ab")
old = module(INPUT/"stripe412.py","95fed0f50719885964493bbb2c373f80a9ab7f525cf0e425fdc97b5b762867d9")
ask = module(INPUT/"requests412.py","43553bdf0aa1afb94fbbfc51ec8cbbb696fb91419df55081361e7874e15ddd67")["ask"]
Reader = module(INPUT/"reader408.py","26b0528b560bd1003ce43ac921d56942700528bafe9ce16ba0f1fbb5f753cb2d")["Reader"]
reference = json.loads(source(D/"run414.json","9ff071320a12ca47b6cee2219263c70027feb077eb837fa6b1b5e594b746b335"))
pins = json.loads(source(INPUT/"pins408.json","8a0683c0d8085f00dbd28e442680469096e7feb736ee403e29926f853ad6abbb"))
bundle = P.parent / "work412/parallel"
receipt = {"root":ROOT, "original":OLD, "data_sha256":pins["expected_sha256"],
           "full_partitions":{}, "cold_frames":{}, "one_shot":{}, "trace":{}}


class Trace:
    def __enter__(self):
        self.f = (P/"catalog.bin").open("rb",buffering=0)
        self.reads = []
        return self

    def __exit__(self,*args):
        self.f.close()

    def seek(self, offset):
        self.f.seek(offset)

    def read(self,n):
        pos = self.f.tell()
        b = self.f.read(n)
        self.reads.append([pos,len(b)])
        return b


def costs(index, received):
    pages = sum(row["page_B"] for row in index.receipts)
    proofs = sum(row["proof_B"] for row in index.receipts)
    request = sum(row["request_B"] for row in index.receipts)
    response = sum(row["response_B"] for row in index.receipts)
    metadata = request + response + 64
    return dict(page_B=pages, proof_B=proofs, request_B=request, response_B=response,
                two_pins_B=64, metadata_B=metadata, data_wire_B=received,
                reader_binary_B=194, total_B=metadata+194+received,
                saving_vs_flat_preloaded_B=660-metadata, saving_vs_flat_requested_B=736-metadata)


class Validate(unittest.TestCase):
    def page(self, directory, end):
        req = directory.request_through(end)
        with Trace() as stream:
            res = m["reply"](stream,req)
        info = directory.accept(req,res)
        self.assertEqual(info["source_read_B"],sum(b for _,b in stream.reads))
        self.assertEqual(info["request_B"],38)
        self.assertEqual(info["response_B"],38+info["page_B"]+info["proof_B"])
        self.assertIsNone(directory.request_through(end))
        return dict(ranges=stream.reads,**info)

    def view(self,r):
        return Reader.from_receiver(r,pins["size"],pins["expected_sha256"],pins["pin"],pins["frame_sha256"])

    def verify(self, snap, j):
        ref = pins["frames"][j-1]
        self.assertEqual((snap.sequence,snap.micros),(j,ref["micros"]))
        for key,blob in (("checkpoint",snap.frame),("hidden",snap.hidden),("visible",snap.visible)):
            self.assertEqual(sha(blob),ref[key])

    def data(self,rec,i):
        asks = ask(rec,i)
        ref = reference["steps"][i]
        self.assertEqual(list(asks),ref["roles"])
        for role,q in asks.items():
            name = str(i+1)+role
            self.assertEqual(q,(D/(name+".req")).read_bytes())
            res = (D/(name+".reply")).read_bytes()
            self.assertEqual(res,old["serve"]((bundle/(role+".pkg")).read_bytes(),q))
            rec.accept(res,q)
            receipt["trace"][name] = {"query":sha(q),"reply":sha(res),"wire_B":len(q)+len(res)}
        self.assertEqual(rec.ledger,ref["cumulative"])

    def test_rebuild(self):
        catalog = source(P/"catalog.bin","07a597901ef0f1db156c90229c8ba3251af700912669b8c6e122deba60d3e439")
        original = source(D/"index.bin",OLD)
        self.assertEqual(m["prepare"](original,OLD),(catalog,ROOT))
        self.assertEqual((bundle/"index.bin").read_bytes(),original)

    def test_single_cold_frame(self):
        for j, length in enumerate((1383,1772,2090,2899),1):
            idx = m["Directory"](OLD,ROOT)
            page = self.page(idx,j)
            r = m["Receiver"](idx)
            view = self.view(r)
            for i in range(j):
                self.data(r,i)
            snap = view.load(j)
            self.verify(snap,j)
            self.assertIsNone(view.current())
            self.assertEqual(snap.read_bytes,length)
            self.assertEqual(bool(r.missing(0,2899)),j<4)
            self.assertFalse(view.complete)
            if j==4:
                self.assertEqual(view.verify_all(),pins["expected_sha256"])
            receipt["cold_frames"][str(j)] = dict(directory=page, **costs(idx,r.ledger["wire_B"]))

    def test_all_partitions(self):
        # 2^3 partitions, including cold metadata, strict pages and first-plus-rest.
        for selected in product((0,1),repeat=3):
            steps = [i+1 for i,want in enumerate(selected) if want]+[4]
            idx = m["Directory"](OLD,ROOT)
            r = view = None
            history, held = [], []
            for j in range(1,5):
                part = None
                if j>idx.count:
                    part = self.page(idx,next(end for end in steps if end>=j))
                if r is None:
                    r = m["Receiver"](idx)
                    view = self.view(r)
                before = view.current()
                self.data(r,j-1)
                self.assertIs(before,view.current())
                state = view.switch(j)
                self.assertEqual(state.read_bytes,reference["steps"][j-1]["read"])
                held.append(state)
                for k,snap in enumerate(held,1):
                    self.verify(snap,k)
                history.append(dict(page=part, **costs(idx,r.ledger["wire_B"])))
            self.assertEqual(idx.prefix, source(D/"index.bin",OLD))
            self.assertEqual(view.verify_all(),pins["expected_sha256"])
            self.assertTrue(view.complete)
            flat = old["Receiver"](idx.prefix,OLD)
            for i in range(4):
                self.data(flat,i)
            self.assertEqual(r.full(),flat.full())
            self.assertEqual(history[-1]["metadata_B"],628+64+76*len(steps)+32*(len(steps)-1))
            receipt["full_partitions"]["-".join(map(str,steps))] = history

    def test_one_shot(self):
        for pair in combinations("ABC",2):
            idx = m["Directory"](OLD,ROOT)
            self.page(idx,4)
            r = m["Receiver"](idx)
            for role in pair:
                q = r.request(role,63)
                r.accept(old["serve"]((bundle/(role+".pkg")).read_bytes(),q),q)
            self.assertEqual(r.ledger["wire_B"],3066)
            view = self.view(r)
            self.assertEqual(view.verify_all(),pins["expected_sha256"])
            self.verify(view.load(4),4)
            receipt["one_shot"]["".join(pair)] = costs(idx,r.ledger["wire_B"])


if __name__ == "__main__":
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Validate))
    if not result.wasSuccessful():
        raise SystemExit(1)
    print(json.dumps(dict(tests=result.testsRun,**receipt),indent=2,sort_keys=True))
