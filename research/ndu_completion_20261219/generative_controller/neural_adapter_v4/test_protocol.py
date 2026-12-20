import itertools
import json
import math
from pathlib import Path
import unittest
import numpy as np
from objectives import coefficients, missing_accuracy
from checkpoint_bytes import inspect
from freeze_experiment import build


def tiny_archive(a,b):
    chunks,header,offset=[],{},0
    for name,value in (("A",a),("B",b)):
        raw=np.asarray(value,dtype="<f4").tobytes()
        header[name]={"dtype":"F32","shape":list(value.shape),"data_offsets":[offset,offset+len(raw)]}
        offset+=len(raw);chunks.append(raw)
    encoded=json.dumps(header,separators=(",",":")).encode()
    encoded+=b" "*((-len(encoded))%8)
    return len(encoded).to_bytes(8,"little")+encoded+b"".join(chunks)


class ProtocolChecks(unittest.TestCase):
    def test_constant_rewards(self):
        for arm in ("ndu_self_normalized","ndu_unbiased_m"):
            self.assertEqual(coefficients([.3]*8,arm)[0],[0.]*8)

    def test_M_matches_explicit_LOO(self):
        c,w=coefficients([i/7 for i in range(8)],"ndu_unbiased_m")
        expected=[(x-(math.fsum(w)-x)/7)/8 for x in w]
        self.assertLess(max(abs(x-y) for x,y in zip(c,expected)),1e-16)

    def test_same_batch_gradient_scale(self):
        rewards=[0.,.1,.2,.3,.4,.5,.6,1.]
        m,w=coefficients(rewards,"ndu_unbiased_m")
        sn,_=coefficients(rewards,"ndu_self_normalized")
        scale=2*sum(w)/7
        self.assertLess(max(abs(a-scale*b) for a,b in zip(m,sn)),1e-16)

    def test_four_group_enumerated_unbiased_gradient(self):
        p=[.3,.7];reward=[[.1,.9],[.2,.6]]
        expected=.5*sum(q*(1-q)*(math.exp(-2*r[1])-math.exp(-2*r[0])) for q,r in zip(p,reward))
        observed=probability_sum=0.
        for contexts in itertools.product(range(2),repeat=4):
            for actions in itertools.product(range(2),repeat=8):
                chance=1/16;rewards=[];score=[]
                for i,a in enumerate(actions):
                    context=contexts[i//2];q=p[context]
                    chance*=q if a else 1-q
                    rewards.append(reward[context][a]);score.append(a-q)
                c,_=coefficients(rewards,"ndu_unbiased_m")
                observed+=chance*sum(x*y for x,y in zip(c,score));probability_sum+=chance
        self.assertLess(abs(probability_sum-1),1e-12)
        self.assertLess(abs(observed-expected),1e-13)

    def test_reward_uses_only_holes(self):
        self.assertEqual(missing_accuracy("a_c_","axcy","abcd"),0.)
        self.assertEqual(missing_accuracy("a_c_","abcy","abcd"),.5)

    def test_checkpoint_independent_parser(self):
        a=np.arange(12,dtype=np.float32).reshape(4,3);b=np.zeros((6,4),dtype=np.float32)
        identity,arrays=inspect(tiny_archive(a,b))
        self.assertEqual(identity["shapes"],{"A":[4,3],"B":[6,4]})
        self.assertTrue(np.array_equal(arrays["A"],a))
        b[0,0]=np.nan
        with self.assertRaises(ValueError):inspect(tiny_archive(a,b))

    def test_schedule_labels_and_counts(self):
        plan,train,public,labels,modules=build(Path(__file__).parent)
        self.assertEqual(len(train["packets"]),32)
        self.assertEqual(len(public["packets"]),96)
        self.assertEqual(len(labels["packets"]),32)
        self.assertTrue(all(r["experimental_split"]=="train" for r in train["packets"]))
        self.assertEqual(sum(len(r) for r in plan["training"]["continuation_schedule"]),64)
        self.assertEqual(plan["training"]["total_optimizer_steps"],56)
        self.assertEqual(plan["physical_cost"]["phase1_sampled_generation_calls"],256)
        self.assertEqual(plan["evaluation"]["calls"],384)


if __name__=="__main__":unittest.main()
