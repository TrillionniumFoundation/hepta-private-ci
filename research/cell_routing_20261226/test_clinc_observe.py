from pathlib import Path
import tempfile
import unittest

from clinc_observe import commit,digest,packets,validate_record


class Capture(unittest.TestCase):
    def test_parent_coverage_and_menu(self):
        owners=[i//15 for i in range(150)]
        meta={"key":"s"}
        head=digest(meta)
        row=dict(index=0,parent=head,events=[[i,1,15+i] for i in (3,0,2,1)],duration=3)
        expected=validate_record(row,0,head,owners)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            commit(p/"event-0000.json",row)
            self.assertEqual(packets(p,meta,owners),(expected,[[row["events"],3]]))
            with self.assertRaisesRegex(ValueError,"sequence"):
                packets(p,{"key":"q"},owners)
            commit(p/"event-0002.json",row)
            with self.assertRaisesRegex(ValueError,"gap"):
                packets(p,meta,owners)
        for bad in ([3,1,149],[2,1,16],[False,1,17],[3,1,-1]):
            row["events"][0]=bad
            with self.assertRaises(ValueError):
                validate_record(row,0,head,owners)


if __name__=="__main__":
    unittest.main()
