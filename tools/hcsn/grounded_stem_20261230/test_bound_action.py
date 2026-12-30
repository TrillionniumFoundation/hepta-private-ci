"""No new external data. Sanity checks on the frozen proposal logic and paired aggregates."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

import bound_eval as e
from bound_action import BoundChild,WEIGHTS,MINIMUM,MARGIN,hia_action
from policy import ThetaMemory


def load(name):
    data=json.loads((e.HERE/f'bound_{name}.json').read_bytes())
    if data['model_lock']!=e.PIN or data['device_actions']!=0:
        raise ValueError('invalid aggregate')
    return data['results']


class Bound(unittest.TestCase):
    def test_runner_pins(self):
        for filename in ('BOUND_ACTION_FROZEN.sha256','BOUND_EVAL_FROZEN.sha256'):
            for line in (e.HERE/filename).read_text().splitlines():
                pin,name=line.split('  ',1)
                file=e.HERE/name
                if not file.is_file():
                    file=e.BASE/name
                self.assertEqual(sha256(file.read_bytes()).hexdigest(),pin)

    def test_hia_veto_and_tie(self):
        high=[1,1,1,1,1,0,0]
        for j in (5,6):
            veto=high.copy()
            veto[j]=1
            self.assertLess(sum(x*y for x,y in zip(veto,WEIGHTS,strict=True)),MINIMUM)
            self.assertEqual(hia_action.choose([veto],WEIGHTS,MINIMUM,MARGIN)[0],-1)
        self.assertEqual(hia_action.choose([high,high],WEIGHTS,MINIMUM,MARGIN)[0],-1)

    def test_reordering_and_wrong_type(self):
        kernel=ThetaMemory(backend='hia')
        def candidate(kind,x):
            return dict(kind=kind,text='Willow',value='',xy=[x,81],active=False,checked=False)
        a,b=candidate('button',23),candidate('link',91)
        def run(ns,q='Click the "Willow" button.'):
            return BoundChild('full',kernel).propose(dict(nodes=ns,q=q,p=[]))
        for ns in ([a,b],[b,a]):
            self.assertEqual(run(ns).point,(23,81))
            self.assertIsNone(run(ns,'Do not click the "Willow" button.'))
        self.assertIsNone(run([b]))
        self.assertIsNone(run([a,candidate('button',125)]))

    def test_action_score_is_not_a_status(self):
        self.assertEqual(e.status([25,20,None],None,True),'false_action')
        self.assertEqual(e.status([25,20,'x'],[20,10,30,30],True),'wrong_action')
        self.assertEqual(e.status([30,20,None],[20,10,30,30],True),'wrong_action')
        self.assertEqual(e.status([20,10,None],[20,10,30,30],True),'correct_action')
        self.assertEqual(e.status({'error':'timeout'},None,False),'exception')
        self.assertEqual(e.status([25,20,'x'],[25,20,'X'],False),'wrong_action')

    def test_input_and_prediction_seals(self):
        with self.assertRaises(ValueError):
            e.predict([dict(q='X',p=[],nodes=[],want=None)])
        obs=[dict(q='X',p=[],nodes=[])]
        records={m.__name__:[None] for m in e.MODELS}
        seal=e.digest([e.digest(obs),records])
        refs=[('example',None)]
        e.summarize(obs,records,seal,refs,False)
        records['BoundChild']=[(1,2,None)]
        with self.assertRaises(ValueError):
            e.summarize(obs,records,seal,refs,False)
        with self.assertRaises(ValueError):
            e.summarize(obs,records,seal,[],False)

    def test_denominators_and_disagreements(self):
        panels=[*load('old').values(),*load('bilingual').values(),load('glance')]
        for p in panels:
            self.assertEqual(p['n'],sum(x['n'] for x in p['per_kind'].values()))
            self.assertEqual(p['n'],p['present']+p['absent'])
            for model,m in p['models'].items():
                self.assertEqual(m['correct'],sum(m[k] for k in e.OK))
                self.assertEqual(p['n'],sum(m[k] for k in e.ALL))
                for key in e.ALL:
                    self.assertEqual(m[key],sum(x['models'][model][key] for x in p['per_kind'].values()))
                for ref,table in p['paired'][model].items():
                    self.assertEqual(sum(table['transitions'].values()),p['n'])
                    self.assertEqual(table['gained']-table['lost'],m['correct']-p['models'][ref]['correct'])
                    for k in e.ALL:
                        self.assertEqual(m[k],sum(v for s,v in table['transitions'].items()
                                                    if s.split('->')[1]==k))
                        self.assertEqual(p['models'][ref][k],sum(v for s,v in table['transitions'].items()
                                                                  if s.split('->')[0]==k))

    def test_old_regression_and_fresh_language_pairs(self):
        first=load('old')['propose_cases.jsonl']
        self.assertEqual(first['models']['Policy']['correct'],44)
        self.assertEqual(first['models']['Policy']['false_action'],26)
        bilingual=load('bilingual')['bilingual_holdout.jsonl']
        groups=bilingual['per_kind']
        scenarios={k[:-3] for k in groups}
        self.assertEqual(len(scenarios),25)
        for group in scenarios:
            for lang in ('en','zh'):
                entry=groups[group+'_'+lang]
                self.assertEqual((entry['present'],entry['absent']),(1,1))
        for m,k in [('Policy',0),('RelationChild',8),('GroundedChild',7),('BoundChild',13)]:
            both=sum(all(groups[g+'_'+lang]['models'][m]['correct']==2 for lang in ('en','zh'))
                     for g in scenarios)
            self.assertEqual(both,k)


if __name__=='__main__':
    unittest.main()
