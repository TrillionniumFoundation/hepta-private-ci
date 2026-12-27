"""Exhaustive toy endings plus randomized prefix-policy identity tests. No checkpoints."""
import itertools,random,unittest,sys,json
from pathlib import Path
from analyse import (CAP,CUTS,END,EXIT,ARMS,PHASES,PAIRS,prepare,comparison,trajectory,split,
                     analyse,net,cross)
from counter import encode,HERE
SPACE=1
TEXT=2


class Tokenizer:
    def encode(self,s,add_special_tokens=False):
        assert s==' '
        return [SPACE]

    def decode(self,z,skip_special_tokens=False):
        def token(x):
            return ' ' if x==SPACE else str(x-15) if 15<=x<=24 else '#'
        return ''.join(map(token,z))


def grade(ids,thinking,target):
    if not ids or ids[-1] not in END:
        return 0
    z=ids[:-1]
    if thinking:
        if EXIT not in z:
            return 0
        z=z[z.index(EXIT)+1:]
    return int([t for t in z if t!=SPACE]==[15+target])


def toy():
    rng=random.Random(7289)
    tokenizer=Tokenizer()
    items={}
    for phase in PHASES:
        arms={}
        for arm in ARMS:
            rows=[]
            for j in range(40):
                n=rng.choice([1,2,5,16,32,79,128])
                z=rng.choices([SPACE,TEXT,EXIT,15,16,17],k=n)
                if n<CAP or rng.randrange(2):
                    z[n-1]=rng.choice(END)
                if j%5==1:
                    z=([EXIT] if phase=='on' else [])+[15+j%2,END[0]]
                rows.append(prepare(z,phase=='on',j%2,tokenizer))
            arms[arm]=rows
        items[phase]=arms
    return analyse(items,tokenizer)


class TestPolicy(unittest.TestCase):
    def setUp(self):
        self.tok=Tokenizer()

    def test_endings(self):
        for n in range(5):
            for x in itertools.product([SPACE,TEXT,EXIT,15,16],repeat=n):
                z=list(x)+[END[0]]
                for on in (False,True):
                    for label in (0,1):
                        record=prepare(z,on,label,self.tok)
                        for t in range(1,len(z)+1):
                            a=record.point(t)
                            self.assertEqual(a['correct'],grade(z[:t],on,label))
                            scores=[grade(z[:j]+[END[0]],on,label) for j in range(t)]
                            self.assertEqual(a['oracle'],max(scores))
                            legal=[j for j in range(t) if any(grade(z[:j]+[END[0]],on,q) for q in (0,1))]
                            self.assertEqual(a['early'],scores[legal[0]] if legal else 0)

    def test_missing_bound(self):
        a=prepare([END[0]],False,0,self.tok)
        b=prepare([15,END[0]],False,0,self.tok)
        self.assertEqual(cross(a,b,CAP,self.tok,SPACE),(0,1,1))
        self.assertEqual(cross(b,a,CAP,self.tok,SPACE),(0,0,0))
        self.assertEqual(cross(a,b,1,self.tok,SPACE),(0,0,0))
        self.assertEqual(comparison([a],[b],CAP,self.tok,SPACE)['cross']['twice_content'],[0,1])

    def test_duration(self):
        a=prepare([15]+[SPACE]*126+[END[0]],False,0,self.tok)
        b=prepare([15,END[0]],False,0,self.tok)
        self.assertEqual(split(a,b),('continue_to_end',2))
        info=trajectory([a],[b])['continue_to_end']
        self.assertEqual(info['area'],126)
        self.assertEqual(info['timing'],126)
        self.assertEqual(info['gain'],0)
        self.assertEqual(comparison([a],[b],64,self.tok,SPACE)['policy_difference'],1)
        self.assertEqual(comparison([a],[b],64,self.tok,SPACE)['later_continuation'],1)

    def test_invalid(self):
        for z in ([],[1],[15,END[0],16,END[1]],[SPACE]*129):
            with self.assertRaises(AssertionError):
                prepare(z,False,0,self.tok)

    def test_censor(self):
        a=prepare([SPACE]*127+[15],False,0,self.tok)
        b=prepare([15]+[TEXT]*127,False,0,self.tok)
        self.assertEqual(a.point(CAP)['oracle'],0)
        self.assertEqual(b.point(CAP)['early'],1)
        self.assertEqual(cross(a,b,CAP,self.tok,SPACE),(0,0,0))

    def test_ensemble(self):
        stat=toy()
        self.assertLess(len(encode(stat)),96000)
        for phase in PHASES:
            for name,result in stat[phase]['pairs'].items():
                self.assertEqual(sum(v['n'] for v in result['split'].values()),40)
                for t in CUTS:
                    report=result[str(t)]
                    net_correct=net(report['cells']['correct'])
                    joint=net(report['common_answer'])
                    reach=report['only_b_correct']-report['only_a_correct']
                    self.assertEqual(net_correct,joint+reach+report['policy_difference'])
                    lo,hi=report['cross']['twice_content']
                    c,d=report['cross']['twice_clock']
                    self.assertEqual(lo+d,2*net_correct)
                    self.assertEqual(hi+c,2*net_correct)


if __name__=='__main__':
    unittest.main()
