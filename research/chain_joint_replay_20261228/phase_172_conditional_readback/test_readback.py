"""Cross-check by merging sampling windows with all independently ordered readback events."""
from pathlib import Path
import json,sys,unittest
from itertools import product
sys.path.insert(0,str(Path(__file__).resolve().parent))
from readback import archive,events,project,LOGS,N,STEPS,sha,D
class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files=archive(*sys.argv[1:]);cls.reports=json.loads((D/'result.json').read_bytes())['results']
    def test_interleaved_monotonic_sequences(self):
        profiles=[]
        for name in LOGS:
            ev,stamps,entrances=events(self.files[name]);rows=project(ev)
            summary=self.reports[name];lo,hi=summary['witness']['offsets']
            self.assertEqual(len(rows),402)
            triples=[]
            for lower,t,upper in stamps:triples.append((lower,upper,'marker',t))
            for lower,upper,sec in entrances:triples.append((lower,upper,'entrance',sec))
            for item in rows:triples.append((*item['interval'],'readback',item))
            triples.sort()
            self.assertTrue(all(a[1]<=b[0]for a,b in zip(triples,triples[1:])))
            self.assertEqual(len(triples),2868)
            occupancy=[]
            for offset in (lo,hi):
                self.assertTrue(all(lower<=v-offset<=upper for lower,upper,kind,v in triples if kind=='marker'))
                for bits in product((0,1),repeat=2):
                    choices=iter(bits);last=-1;shifted=[]
                    for x,y,kind,item in triples:
                        if kind=='marker':
                            t=item-offset
                        elif kind=='entrance':
                            t=(x+y)//2
                            self.assertEqual((t+offset)//N,item)
                        else:
                            l,r=item['buckets']
                            if l==r:t=(x+y)//2
                            else:
                                tick=r*N-offset
                                self.assertTrue(x+2<tick<y-2)
                                t=tick-1+next(choices)
                                shifted.append((t+offset)//N-item['sampled'])
                            self.assertIn((t+offset)//N,(l,r))
                        self.assertTrue(x<=t<=y)
                        self.assertLessEqual(last,t);last=t
                    self.assertEqual(tuple(shifted),bits)
                    occupancy.append(tuple(shifted))
            self.assertEqual(len(set(occupancy)),4);profiles.append(set(occupancy))
        self.assertEqual(len({a+b for a,b in product(*profiles)}),16)
    def test_recovery_inequalities(self):
        for name in LOGS:
            ev=events(self.files[name])[0];admissions={};lag=[];missing=[];reset=[]
            for i,(owner,height,op,b,s,entered,end)in enumerate(ev):
                if op=='admit':admissions[owner,height]=(b[2],entered[0])
                if op!='recover':continue
                self.assertIsNone(s)
                self.assertEqual(ev[i+1][:3],(owner,height,'history_after'))
                x,y=end[-1],ev[i+1][3][0]
                a,c=admissions[owner,height]
                corners=[(read-start,b[0]-start,read-b[0])for start,read in product((a,c),(x,y))]
                self.assertTrue(all(total==saved+tail and total>saved>tail>0 for total,saved,tail in corners))
                for j,v in enumerate([lag,missing,reset]):
                    vals=[q[j]for q in corners];v.append([min(vals),max(vals)])
            self.assertEqual(len(lag),36)
            evidence=self.reports[name]
            for rows,metric in zip((lag,missing,reset),(evidence['first_admission_to_active_ns']['recover'],
                   evidence['removed_when_reset_ns'],evidence['reset_to_recovery_read_ns']),strict=True):
                self.assertEqual(min(v[0]for v in rows),metric['min_lower'])
                self.assertEqual([max(v[i]for v in rows)for i in (0,1)],metric['max_bounds'])
            self.assertLess(max(q[1]for q in reset),min(q[0]for q in lag))
    def test_operation_coverage(self):
        for name in LOGS:
            log=self.files[name]
            events_by_kind={k:0 for k in STEPS};admit_labels=[]
            for line in log.splitlines():
                if b'PON_WALL_REOPEN 'not in line:continue
                r=json.loads(line.partition(b'PON_WALL_REOPEN ')[2])
                record={entry[0]:entry for entry in r['events']}
                for op in record:
                    if op in events_by_kind:events_by_kind[op]+=1
                admit_labels.append(record['activate'][2]-record['admit'][2])
                if 'recover'in record:
                    self.assertLessEqual(record['history_before'][2],record['history_after'][2])
                    self.assertEqual(record['reopen'][2:4],[None,None])
            self.assertEqual(events_by_kind,dict(admit=165,activate=165,reopen=36,recover=36))
            self.assertEqual(sum(admit_labels),self.reports[name]['first_admission_to_active_seconds']['admit']['later'])
            self.assertTrue(set(admit_labels)<={0,1})
if __name__=='__main__':unittest.main(argv=[sys.argv[0]],verbosity=2)
