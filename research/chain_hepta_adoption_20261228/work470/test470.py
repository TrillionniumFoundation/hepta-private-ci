"""Run python3 -ISBO test470.py. Tests only synthetic bytes and prior aggregate receipts."""
from pathlib import Path
from hashlib import sha256
import json
import runpy
import struct
import unittest

here=Path(__file__).resolve().parent
v=runpy.run_path(str(here/'verify470.py'))

class Schedules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w,cls.p,cls.s=v['load']()
        cls.ref=v['reconstruct']()
        cls.wit=v['check_witness'](json.loads((here/'witness470.json').read_bytes()),cls.ref)
    def test_mapping_every_address(self):
        # Verify both boundaries of all eight chapters, and every valid address.
        offset=0
        for j,n in enumerate(self.w['DIMS']):
            for x in range(n-256):
                self.assertEqual(self.w['split'](offset+x),(j,x))
            offset+=n-256
        self.assertEqual(offset,self.w['BOUND'])
    def test_exact_block_order(self):
        data=[bytes((j+k*7)%256 for k in range(261))for j in range(8)]
        positions=[(j,(j+i)%4)for i in range(2)for j in range(8)]
        ref=self.w['paired'](data,positions)
        for mode in ('A','B','C'):
            raw=sha256()
            canonical=sha256()
            for i in (0,8):
                length=256 if mode=='A'else 64
                lanes=32 if mode=='B'else 8
                sub=[(ch,j+t)for ch,j in positions[i:i+8] for t in range(0,256,length)]
                parts=[[],[]]
                for m in range(0,len(sub),lanes):
                    for side in (0,1):
                        group=b''.join(struct.pack('<q',data[ch][j+side+x])for ch,j in sub[m:m+lanes] for x in range(length))
                        raw.update(group)
                        parts[side].append(group)
                canonical.update(b''.join(parts[0]+parts[1]))
            self.assertEqual(raw.hexdigest(),ref['raw_c' if mode=='C' else 'canonical_xy'])
            self.assertEqual(canonical.hexdigest(),ref['canonical_xy'])
    def test_coverage_identities(self):
        for q in self.ref['seeds']:
            h=q['histogram']
            self.assertEqual(sum(h),104061)
            self.assertEqual(sum(i*n for i,n in enumerate(h)),204800)
            for mode in q['modes'].values():
                self.assertEqual(mode['duplicate_targets_within_updates']+mode['repeat_updates_for_positions'],q['visits_after_first'])
                self.assertEqual(mode['same_position_and_context_length_repeats']+mode['additional_distinct_context_lengths'],q['visits_after_first'])
            self.assertEqual(q['modes']['A']['duplicate_targets_within_updates'],q['modes']['B']['duplicate_targets_within_updates'])
            self.assertEqual(q['modes']['B']['resets'],q['modes']['C']['resets'])
            self.assertEqual(q['modes']['A']['updates'],q['modes']['B']['updates'])
    def test_witness_and_incomplete(self):
        self.assertEqual(sum(w['upstream_matches'] for w in self.wit),12)
        row=dict(seed=2963,mode='C')
        item=v['inspect']([row],self.ref)[0]
        self.assertIsNone(item['fields']['raw_xy'])
        self.assertFalse(item['matched'])
    def test_preimages(self):
        from collections import Counter
        before=Counter()
        for j,n in enumerate(self.w['DIMS']):
            for k in range(n-256):
                for i in range(4):
                    before[j,k+64*i]+=1
        counts={str(k):a for k,a in Counter(before.values()).items()}
        self.assertEqual(counts,self.ref['subdivision']['addresses_by_preimages'])
if __name__=='__main__':
    unittest.main()
