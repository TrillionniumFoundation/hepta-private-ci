"""Check the incremental Git contents of the seven pinned comparison lists."""
from hashlib import sha1
import json
import os
from pathlib import Path
import unittest


def rows():
    return json.loads(Path(__file__).with_name("audit55.json").read_bytes())


class Updates(unittest.TestCase):
    def test_chain(self):
        for name,summary in (("hepta-private-ci",(106,434,84)),("Trillionnium-Chain",(4,17,4))):
            run = [r for r in rows() if r["repo"]==name]
            self.assertEqual((sum(r["commits"] for r in run),sum(r["paths"] for r in run),
                              sum(len(r["docs"]) for r in run)),summary)
            self.assertEqual([r["end"] for r in run[:-1]],[r["start"] for r in run[1:]])
            for r in run:
                for filename,digest in r["docs"]:
                    path = Path(filename)
                    self.assertTrue(path.suffix==".md" and not path.is_absolute() and ".." not in path.parts)
                    self.assertEqual(len(bytes.fromhex(digest)),20)

    @unittest.skipUnless(os.environ.get("PEER_DOCS"),"requires historical Git snapshots")
    def test_bodies(self):
        n = 0
        for row in rows():
            root = Path(os.environ["PEER_DOCS"])/("peer"+str(row["archive"]))
            for path,expected in row["docs"]:
                body = (root/path).read_bytes()
                self.assertEqual(sha1(b"blob %d\0"%len(body)+body).hexdigest(),expected)
                n += len(body)
        self.assertEqual(n,415686)
