"""Synthetic smoke and counterexample. Never fetch, open or score benchmark data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys, subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from protocol import D, N, h, pack, parse, show, need
import gateway, infer, score
import numpy as np
from fractions import Fraction as F
EXAMPLES = [
    ("A club had some badges. It now has 21 badges. It started with 5 badges. How many badges did it buy?", "16"),
    ("A jar now has a total of 12 coins after 8 were sold. How many coins were there initially?", "20"),
    ("A stall had some pens. It now has 9. It started with 3 pens. How many pens did it buy?", "6"),
    ("A hall has some seats. There are 13 seats now and 5 seats are blue. What is the count of seats that are not blue?", "8"),
    ("A room now has 23 stamps. 5 were added. How many stamps were there initially?", "18"),
    ("A box had some oranges and has 23 oranges now. Another has 5. How many more oranges are in the first box?", "18"),
    ("A class has 2 books and 3 more books. How many books are there in all?", "5"),
    ("The basket had 5 plums, got 4 more plums, and gave away 2 plums. How many plums are left?", "7"),
    ("A blue kite went over the hill. Where is it?", None),
    ("A club divided 7 oranges equally among 3 musicians. How many oranges did each musician receive?", None),
    ("The club split 5 rolls equally among 2 tables. How many rolls are at each table?", "2.5"),
]

def fail(fn):
    try:
        fn()
    except ValueError:
        return 1
    raise AssertionError('expected rejection')

def smoke(weights):
    signs = infer.signs(weights)
    denied = 0
    # Eleven hand-written inputs exercise all six changed addresses and three rejection paths.
    # Additional repeated, synthetic inputs check the exact size and 15 percent boundary.
    many = EXAMPLES + [EXAMPLES[6]]*(N-len(EXAMPLES))
    records = [pack(dict(question=q,answer=None if a is None else '#### '+a)) for q,a in many]
    raw = b'\n'.join(records)+b'\n'
    rev, expected = '0'*40,h(raw)
    with TemporaryDirectory(dir=D) as tmp:
        root = Path(tmp)
        path = root/'artificial.jsonl'
        path.write_bytes(raw)
        folder = root/'mock'
        ticket = gateway.prepare(path,rev,expected,folder)
        prediction = infer.predict(weights,folder)
        digest = prediction['sha256']
        # A fresh command-line interpreter gets only the weights and projected questions.
        isolated = root/'isolated'
        def child(script,*args):
            return parse(subprocess.check_output([sys.executable, '-IB', D/script, *args]))
        need(child('gateway.py',path,rev,expected,isolated)==ticket)
        path.unlink()
        need(child('infer.py',weights,isolated)==prediction)
        need((folder/'events.json').read_bytes()==(isolated/'events.json').read_bytes())
        sealed = score.locked(folder,digest)
        prior = [EXAMPLES[0][0], EXAMPLES[1][0].replace('jar','box')]
        result = score.evaluate(raw,sealed,prior)
        a = result['panels']['all']
        m = prediction['report']
        need(m['touched'] == m['changed_actions'] == 6)
        need(all(x['action_changed']==1 and x['planned']==1 for x in a['exposure']['slots']))
        need(a['paired']['lost_correct']==a['paired']['new_wrong']==1)
        need(a['paired']['nominal_total']==4 and not result['primary']['strict'])
        need(all(v['passed'] for v in a['absolute'].values()))
        need(a['refusals']['parent_main']=={'stop':4,'screen':1,'numeric':1,'no_plan':1})
        need(a['refusals']['child_single']['multi_disabled']==1)
        need(all(result['panels'][s]['n']>0 for s in ('near','exact','far')))
        for i,old,new in ((1,'4','20'),(4,'18','28')):
            need(sealed[2]['streams']['parent_main']['events'][i][0]==old)
            need(sealed[2]['streams']['child_main']['events'][i][0]==new)
        denied += fail(lambda: gateway.extract(raw,rev,'1'*40))
        denied += fail(lambda: gateway.extract(raw,rev[:12],expected))
        denied += fail(lambda: gateway.extract(raw+records[0],rev,h(raw+records[0])))
        denied += fail(lambda: gateway.extract(b'\n'.join(records[1:]),rev,h(b'\n'.join(records[1:]))))
        dup = b'{"question":"x","question":"y"}\n'+b'\n'.join(records[1:])
        denied += fail(lambda: gateway.extract(dup,rev,h(dup)))
        denied += fail(lambda: score.locked(folder,'1'*64))
        denied += fail(lambda: score.evaluate(raw+b' ',sealed,prior))
        # Reference-only changes preserve projected questions, but not the source or the joint seal.
        other = raw.replace(b'#### 18', b'#### 28')
        denied += fail(lambda: score.evaluate(other,sealed,prior))
        t = gateway.extract(other,rev,h(other))[0]
        need(t['questions']==ticket['questions'] and t!=ticket)
        denied += fail(lambda: infer.predict(weights,folder))
        for file in ['INPUT.json','questions.json','events.json','SEALED.json']:
            p = folder/file
            old = p.read_bytes()
            p.write_bytes(old.replace(b'"question',b'"bad-key',1) if file=='INPUT.json' else old+b' ')
            denied += fail(lambda: score.locked(folder,digest))
            p.write_bytes(old)
        denied += fail(lambda: infer.Readout((weights/'child.u8').read_bytes(), infer.PARENT))
        denied += fail(lambda: infer.Readout((weights/'decoded.u8').read_bytes()[:-1], infer.PARENT))
    # Independent numeric/string and bounded-shift edge cases.
    for raw, val, literal in [('test\n#### -1,234.50',F(-2469,2),'-1234.50'),
                              ('#### 0',F(0),'0'), ('#### .75',F(3,4),'.75'),
                              ('#### 3/4',None,'3'), ('#### 2.3.1',None,'2.3.1'),
                              ('',None,None), (False,None,None)]:
        need(score.label(raw)==(val,literal))
    need(score.state('0',None)==-4 and score.state(None,None)==0)
    need(score.state('5',F('5.00'))==1 and score.state('5','5.00',True)==-4)
    boundary = np.zeros(N,dtype='i1')
    boundary[:197]=1
    need(not score.absolute(boundary)['passed'])
    boundary[197]=1
    need(score.absolute(boundary)['passed'])
    neither = score.compare(boundary,boundary)
    need(neither['empirical_pointwise'] and not neither['strict_improvement'])
    alternative = boundary.copy()
    alternative[198] = 1
    need(score.compare(boundary,alternative)['strict_improvement'])
    alternative[199] = -4
    need(not score.compare(boundary,alternative)['strict_improvement'])
    # A single correction can still be insufficient under old-support TV when harms occur.
    start = np.zeros(N,dtype='i1')
    end = start.copy()
    start[0] = -4
    end[1] = -4
    end[2] = 1
    counter = score.compare(start,end)
    need(counter['nominal_total']==1 and F(counter['tv_lower'])==F(1,N)-F(8,2048)<0)
    return dict(synthetic_only=True, separate_process_without_source=True, templates=len(EXAMPLES), rows=N, denials=denied,
                physical=signs, changed=6, paired=a['paired'], absolute=a['absolute'],
                regressions=[dict(slot=[5,5],correct='18',parent='18',child='28')],
                paths=a['refusals'], exact_near_far={k:result['panels'][k]['n']
                                                     for k in ('exact','near','far')},
                no_change_accepted_as_improvement=False, synthetic_streams={
                    k:v['stream'] for k,v in m['arms'].items()},
                lower_counter=counter['tv_lower'],min_answers=198,combined=a['joint'])
if __name__=='__main__':
    show(smoke(Path(sys.argv[1])))
