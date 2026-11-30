"""New event/framing interface controls only; no original inputs or DP."""
import tempfile
import unittest
import events as E

class EventControls(unittest.TestCase):
    def test_shared_event_cells_cover_exact_windows(self):
        mask=[[True,True,False,False,False,False],[True,False,True,False,False,False]]
        lo=[[0,2,-1,-1,-1,-1],[0,-1,4,-1,-1,-1]]
        hi=[[3,9,-1,-1,-1,-1],[6,-1,9,-1,-1,-1]]
        initial,cells=E.plan(mask,lo,hi,0,9)
        self.assertEqual([(x,y) for x,y,_ in cells],[(0,1),(2,3),(4,6),(7,9)])
        current=[x.copy() for x in initial]
        for left,right,changes in cells:
            for s,a,value in changes:current[s][a]=value
            for k in range(left,right+1):
                for s in range(2):
                    self.assertEqual(current[s],[mask[s][a] and lo[s][a]<=k<=hi[s][a] for a in range(6)])
                    self.assertTrue(any(current[s]))
    def test_adjacent_key_switch_and_input_rejections(self):
        mask=[[True,True,False,False,False,False]]
        initial,cells=E.plan(mask,[[0,1,-1,-1,-1,-1]],[[0,1,-1,-1,-1,-1]],0,1)
        self.assertEqual(initial,[[True,False,False,False,False,False]])
        self.assertEqual([(a,b) for a,b,_ in cells],[(0,0),(1,1)])
        with self.assertRaises(ValueError):E.plan(mask,[[1,1,-1,-1,-1,-1]],[[1,1,-1,-1,-1,-1]],0,1)
        with self.assertRaises(ValueError):E.plan(mask,[[0,1,0,-1,-1,-1]],[[0,1,0,-1,-1,-1]],0,1)
    def test_full_prefix_roundtrip_and_corruption_fail_closed(self):
        values=[{'cell':0,'lo':0,'hi':1,'word':'0000000000000080'},{'cell':1,'lo':2,'hi':9,'delta':[[4,'0000000000000080','0000000000000000']]}]
        with tempfile.TemporaryFile() as f:
            f.write(E.MAGIC)
            E.write_frame(f,values[0]);first_end=f.tell()
            E.write_frame(f,values[1]);f.seek(0);raw=f.read()
            self.assertEqual(list(E.frames(raw)),values)
            self.assertEqual(list(E.frames(raw[:first_end])),values[:1])
            with self.assertRaises(ValueError):list(E.frames(raw[:-1]))
            bad=bytearray(raw);bad[-1]^=1
            with self.assertRaises(ValueError):list(E.frames(bytes(bad)))
            before=f.tell()
            with self.assertRaises(OverflowError):E.write_frame(f,{'cap':True},max_total=before)
            self.assertEqual(f.tell(),before)

if __name__=='__main__':unittest.main()
