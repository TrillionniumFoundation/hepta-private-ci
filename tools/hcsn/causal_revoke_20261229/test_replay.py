"""Independent audit of generated evidence with a real, NumPy-only second path."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'

import unittest
import json
from pathlib import Path
import numpy as np

from inputs import HERE, Q, identity, sources, verified_model, digest, sha
from replay import check_source, validate, FROZEN
from stem import law, word


ROOT=Path(os.environ.get('RESULT_DIR', HERE/'results'))


def scores(key,head):
    # Include the constant affine coordinate in the same dot product.
    h=np.rint(key.astype('d')*Q).astype(np.int64).astype(object)
    matrix=np.rint(head.astype('d')*Q).astype(np.int64).astype(object)
    nums=matrix @ h
    return np.asarray([(-1 if n<0 else 1)*(abs(n)//Q) for n in nums],dtype='<i8').reshape(7,4)


class Verify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.info=json.loads((ROOT/'run.json').read_bytes())
        cls.streams={k:json.loads((ROOT/(k+'.json')).read_bytes()) for k in ('synthetic','public')}

    def test_inputs(self):
        check_source()
        self.assertEqual(FROZEN,self.info['inputs'])
        for path,expected in self.info['source_sha256'].items():
            self.assertEqual(sha((HERE/path).read_bytes()),expected)
        self.assertEqual((self.info['authority'],self.info['actions']),('DENY_ALL',0))
        self.assertEqual(self.info['threads'],'1')
        for name,r in self.streams.items():
            events,probe=sources(name)
            self.assertEqual([event['record'] for event in events],r['source_ids'])
            self.assertEqual(r['probe_id'],probe['record'])
            self.assertEqual([event['seq'] for event in events if event['source']=='R'],[5,8])
            self.assertTrue(all(events[i-1]['x'][0]!=0 for i in (5,8)))
            validate(events,{'R'})
            with self.assertRaisesRegex(ValueError,'duplicate'):
                validate([dict(e,record='duplicate') for e in events],{'R'})

    def test_replay_and_slots(self):
        for r in self.streams.values():
            full,view,clean=[r['states'][key] for key in ('original','view_only','fresh')]
            self.assertEqual(view['state'],full['state'])
            self.assertEqual(view['head'],full['head'])
            self.assertEqual(view['slots'],full['slots'])
            self.assertEqual(view['retained_event_order'],clean['retained_event_order'])
            self.assertEqual(clean['retained_event_order'],[1,2,3,4,6,7,9,10,11,12])
            self.assertEqual(clean,r['states']['suffix'])
            self.assertEqual(clean,r['states']['changed_deleted_inputs'])
            for k in ('MEM','PRED'):
                slot=clean['slots'][k]
                self.assertEqual(slot['first'],view['slots'][k]['first'])
                self.assertEqual(slot['first_ref'],[1,r['source_ids'][0],'base'])
                self.assertEqual(slot['last_ref'],[12,r['source_ids'][-1],clean['version']])
                self.assertTrue(all(a!=b for a,b in zip(slot['last'],view['slots'][k]['last'],strict=True)))
            self.assertEqual(r['view_vs_fresh']['kept_rows_with_changed_output'],[6,7,9,10,11,12])
            self.assertNotEqual(clean['state'],view['state'])
            self.assertNotEqual(clean['head'],view['head'])

    def test_edits(self):
        prior=verified_model('0.1B','ci')
        for name,r in self.streams.items():
            events,_=sources(name)
            old,clean=r['states']['original']['edits'],r['states']['fresh']['edits']
            self.assertEqual(old[0],clean[0])
            self.assertEqual(old[-1]['source'],clean[-1]['source'])
            for field in ('parent','key','dependency','child','target'):
                self.assertNotEqual(old[-1][field],clean[-1][field])
            for branch,expected in [('original',[4,5,9]),('fresh',[4,9])]:
                s=r['states'][branch]
                self.assertEqual([p['seq'] for p in s['edits']],expected)
                parent=digest(prior.head)
                for edit in s['edits']:
                    self.assertEqual(edit['profile'],self.info['profile'])
                    self.assertEqual(edit['source'],identity(events[edit['seq']-1]))
                    self.assertEqual(edit['parent'],parent)
                    self.assertTrue(0<edit['stored_norm']<=.125)
                    parent=edit['child']
                self.assertEqual(s['head'],parent)
                self.assertEqual(s['version'],'derived-9-'+parent)

    def test_future(self):
        for r in self.streams.values():
            p=r['probes']
            self.assertEqual(p['fresh'],p['suffix'])
            self.assertEqual(p['stale_state']['next_state'],p['view_only']['next_state'])
            self.assertEqual(p['stale_head']['next_state'],p['fresh']['next_state'])
            self.assertNotEqual(p['fresh']['next_state'],p['view_only']['next_state'])
            for name,v in p.items():
                d=abs(np.array(v['scores'])-np.array(p['fresh']['scores']))
                self.assertEqual(d.shape,(7,4))
                self.assertEqual(int(d.max()),v['diff_vs_fresh']['max_abs'])
                self.assertEqual(np.count_nonzero(d),v['diff_vs_fresh']['changed'])
                if name=='stale_head':
                    self.assertEqual(np.flatnonzero(d).tolist(),[8])
                if name in ('stale_state','view_only'):
                    self.assertEqual(np.count_nonzero(d),28)

    def test_rejections(self):
        expected=dict(dirty='tainted prefix',damaged='checkpoint pin',
            cross_stream='wrong prefix',changed_prefix='wrong prefix',out_of_order='event order',
            unknown='unknown source',cross_profile='numeric or model profile',
            wrong_weight='patch lineage',old_parent='edit parent',
            absent_recipe='missing deterministic recipe',wrong_dependency='edit dependency')
        for r in self.streams.values():
            self.assertEqual(r['rejections'],expected)

    def test_accounting(self):
        totals={k:0 for k in self.info['total']}
        for r in self.streams.values():
            costs=r['costs']
            self.assertEqual(costs['fresh']['events'],10)
            self.assertEqual(costs['suffix_with_decode']['events'],6)
            self.assertEqual(costs['view_only']['events'],0)
            for name,m in costs.items():
                self.assertGreater(m['ns'],0)
                self.assertEqual(m['body_calls'],24*m['events'])
                self.assertEqual(m['body_pairs'],1024*m['body_calls'])
                self.assertEqual(m['checked_outputs'],28*m['events'])
                self.assertEqual(m['read_calls'],m['events'])
                self.assertEqual(m['slot_calls'],0 if name.startswith('probe_') else
                                 20 if name=='view_only' else 2*m['events'])
                for field in totals:
                    totals[field]+=m[field]
            self.assertGreater(r['checkpoints']['8']['bytes'],r['checkpoints']['4']['bytes'])
            self.assertGreater(r['checkpoints']['4']['bytes'],24*2*1024*8+28*1025*4)
        self.assertEqual(totals,self.info['total'])
        self.assertEqual(totals['events'],78)

    def test_collision(self):
        c=self.info['collision']
        self.assertEqual([int(word(np.asarray(y))) for y in law(np.float64(0),np.float64(0))],c['coefficients'])
        self.assertNotEqual(c['first'],c['second'])
        d,g,r,h,s=c['coefficients']
        for b,a in (c['first'],c['second']):
            self.assertEqual([(b*d+a*g+Q//2)//Q+r,(a*h+Q//2)//Q+s],c['same_next'])

    def test_tombstone_dispatch(self):
        # Exercise the real dispatch logic independently of arithmetic.
        from replay import Replay
        for name in self.streams:
            events,_=sources(name)
            for i in (4,7):
                del events[i]['x']
            called=[]
            api=Replay.__new__(Replay)
            api.initial=np.empty(0)
            api.apply=lambda root,event,available:called.append((event['seq'],event['x']))
            root=api.reconstruct(events,{'R'})
            self.assertEqual(root.cursor,12)
            self.assertEqual([i for i,x in called],[1,2,3,4,6,7,9,10,11,12])

    def test_independent_fresh(self):
        # Do not use Replay, Snapshot, recipe, protected.edit or any HIA kernels.
        # A single unconstrained row admits a direct rank-one solution.
        m=verified_model('0.1B')
        prior=verified_model('0.1B','ci').head
        for name,r in self.streams.items():
            events,probe=sources(name)
            # Retain tombstones and drop both payloads before running the model.
            for pos in (4,7):
                del events[pos]['x']
            validate(events,{'R'})
            branch=r['states']['fresh']
            state=None
            head=m.head.copy()
            for i in (1,2,3,4,6,7,9,10,11,12,13):
                row=events[i-1] if i<13 else probe
                if i==3:
                    head=prior.copy()
                features,state=m.run(np.array(row['x'],dtype='f').reshape(1,1,32),state=state)
                key=features[0,0]
                output=scores(key,head)
                if i in (4,9):
                    patch=next(p for p in branch['edits'] if p['seq']==i)
                    goal=(64*int(output[2,0])+2*Q+int(output[1,0]))/(64*Q)
                    self.assertEqual(goal,patch['target'])
                    x=key.astype('d')
                    w=head[8].astype('d')
                    head[8]=w+x*((goal-x@w)/(x@x))
                    self.assertEqual(digest(head),patch['child'])
                if i in (1,12):
                    where='first' if i==1 else 'last'
                    for j,k in enumerate(('MEM','PRED'),1):
                        self.assertEqual(output[j].tolist(),branch['slots'][k][where])
                if i==12:
                    self.assertEqual(digest(state),branch['state'])
                    self.assertEqual(digest(head),branch['head'])
                if i==13:
                    self.assertEqual(digest(state),r['probes']['fresh']['next_state'])
                    self.assertEqual(output.tolist(),r['probes']['fresh']['scores'])


if __name__=='__main__':
    unittest.main()
