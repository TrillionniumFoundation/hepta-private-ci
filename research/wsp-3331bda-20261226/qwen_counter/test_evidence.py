import json,itertools,tempfile,unittest,math
from pathlib import Path
from counter import HERE,UPSTREAM,JOBS,SLOTS,WEIGHTS,TASKS,load,sha,encode
from audit import factor,study,audit
from forward import aggregate,combine,KEYS
from test_counter import toy


def fake_seal(folder):
    config=json.loads((HERE.parent/'qwen_full'/'first.json').read_bytes())['config']
    raw=encode(config)
    pin=sha(raw)
    (folder/'config.json').write_bytes(raw)
    for k,(arms,phases) in JOBS.items():
        records=[]
        for arm,phase,j in itertools.product(arms,phases,SLOTS):
            name=f'{arm}-{phase}-{j:02d}.json'
            context=dict(config=pin,arm=arm,phase=phase,j=j,weights=WEIGHTS[arm])
            body=dict(context=context,result=dict(inputs=sha(encode(j)),logits=pin))
            data=encode(dict(body=body,digest=sha(encode(body))))
            records.append([name,sha(data)])
            (folder/name).write_bytes(data)
        master=dict(job=k,restored=True,base_verified=True,activation=False,inputs=pin,reloaded=pin,records=records)
        (folder/(k+'.json')).write_bytes(encode(master))


class Mechanisms(unittest.TestCase):
    def test_coalitions(self):
        for a,b in itertools.product(itertools.product([0,1],repeat=3),repeat=2):
            h=combine([dict(greedy=a)],[dict(greedy=b)],'greedy')
            self.assertEqual(h['totals'][0],math.prod(a))
            self.assertEqual(h['totals'][7],math.prod(b))
            factor(h)
            for i,k in enumerate(KEYS):
                if a[i]==b[i]:
                    self.assertEqual(h['sixfold_margins'][k],0)
        a=dict(prob=[.5,.8,.8])
        b=dict(prob=[.1,.4,.9])
        z=combine([a],[b],'prob')
        factor(z)
        self.assertAlmostEqual(z['totals'][4],.5*.8*.9)

    def test_weighted_stop(self):
        from summarize import weighted_stop
        def case(g,c,s):
            return dict(greedy=[1,1,1],prob=[g,c,s],log=list(map(math.log,(g,c,s))),canonical=1,
                        official=1,first_diff=0,other_end=1,other_log=-1.,other_prob=math.exp(-1),
                        end_margin=1.,other_margin=1.)
        x=[case(.4,.5,.9),case(.9,.1,.8),case(.6,.2,.1)]
        y=[case(.8,.2,.2),case(.5,.9,.7),case(.9,.5,.8)]
        results=weighted_stop(aggregate(x,y))
        pairs=[]
        for u,v in zip(x,y,strict=True):
            g,c,e=u['prob']
            h,d,f=v['prob']
            pairs.append(((2*g*c+h*c+g*d+2*h*d)/6,f-e))
        first=sum(k*b for k,b in pairs)/len(pairs)
        actual=first-sum(k for k,b in pairs)*sum(b for k,b in pairs)/len(pairs)**2
        self.assertAlmostEqual(results['weighted_change'],first)
        self.assertLessEqual(results['covariance'][0],actual)
        self.assertGreaterEqual(results['covariance'][1],actual)

    def test_gate(self):
        def row(early):
            p=[.7,.8,.5+.3*early]
            return dict(greedy=[1,1,early],prob=p,log=list(map(math.log,p)),canonical=early,official=early,
                        first_diff=0,other_end=0,other_log=-1,other_prob=math.exp(-1),end_margin=0.,other_margin=0.)
        out=aggregate([row(0)],[row(1)])
        self.assertEqual(out['greedy']['sixfold_margins'],dict(digit_set=0,answer_given_digit=0,end_given_answer=6))
        self.assertEqual(out['natural']['gain'],1)

    def test_log(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            path=Path(d)
            fake_seal(path)
            data,source=load(path)
            self.assertEqual(source['batches'],96)
            f=path/'upper-on-20.json'
            f.write_bytes(f.read_bytes()+b' ')
            with self.assertRaises(AssertionError):
                load(path)

    def test_aggregates(self):
        data=dict(analysis=toy(),natural_audits=960,generated=False)
        study(data)
        data['analysis']['off']['arms']['16']['base']['tokens']+=1_000
        with self.assertRaises(AssertionError):
            study(data)

    def test_receipts(self):
        if not (HERE/'counter.json').is_file():
            self.skipTest('requires aggregate receipts')
        a,b=[json.loads((HERE/f).read_bytes()) for f in ('counter.json','forward.json')]
        other=HERE.parent/'qwen_full'
        report=other/'report-extra.json'
        result=audit(a,b,other/'first.json',report if report.exists() else None)
        self.assertTrue(result['anchor'])
        b['groups']['all']['greedy']['totals'][7]+=1
        with self.assertRaises(AssertionError):
            audit(a,b)


if __name__=='__main__':
    unittest.main()
