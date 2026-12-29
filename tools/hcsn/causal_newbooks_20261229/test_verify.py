"""Local integrity and boundary tests without any source text."""
import unittest
import json
from verify import ROOT,registration,qualify,check_repo

class Checks(unittest.TestCase):
    def test_registration(self):
        reg,prior=registration()
        self.assertEqual(len(reg['candidates']),59)
        self.assertEqual(len(prior),42)

    def test_boundaries(self):
        start=b'*** START OF THE PROJECT GUTENBERG X ***\r\n'
        end=b'***END OF THIS PROJECT GUTENBERG X***\n'
        def data(n):
            return start+b' '*(n-len(start)-len(end)-1)+b'\n'+end
        for n in (100000,500000):
            got=qualify(data(n))
            self.assertNotIn('reason',got)
            self.assertEqual((got['body_start'],got['body_end']),(len(start),n-len(end)))
        for n in (99999,500001):
            self.assertEqual(qualify(data(n))['reason'],'file_size')
        self.assertEqual(qualify(data(120000)+b'\xff')['reason'],'not_utf8')
        self.assertEqual(qualify(start+data(110000))['reason'],'start_marker_count')
        self.assertEqual(qualify(data(110000)+end)['reason'],'end_marker_count')
        self.assertEqual(qualify(start+end+b' '*100000)['reason'],'body_size')

    def test_tree_identity(self):
        entry=json.loads((ROOT/'SOURCES.json').read_bytes())['books'][0]
        tree=json.loads((ROOT/'TREES.json').read_bytes())[str(entry['order'])]
        check_repo(entry,tree,None)
        with self.assertRaises(ValueError):
            check_repo(entry,tree[::-1],None)
        with self.assertRaises(ValueError):
            check_repo(dict(entry,bytes=entry['bytes']+1),tree,None)
        with self.assertRaises(ValueError):
            check_repo(dict(entry,path='unexpected.txt'),tree,None)


if __name__=='__main__':
    unittest.main()
