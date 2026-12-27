"""Independent checks for the joint policy update and saved parameters."""
import unittest
from learn_control import (np,torch,train,json,io,base64,ROOT,load,oracle,actor_for,
                           kernel,flow,test_set as dataset,qualities,compare,open_plans,deepcopy)


class LearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.g = load(oracle)
        cls.steps = kernel(cls.g)

    def test_adjoint(self):
        actor = actor_for(2323)
        x = actor[0].weight
        d = torch.sin(torch.arange(x.numel(),dtype=x.dtype).reshape(x.shape))
        cost = torch.cos(torch.arange(81,dtype=x.dtype))
        def objective():
            return (flow(actor,self.steps)@cost).mean().exp()
        val = objective()
        val.backward()
        with torch.no_grad():
            e = 1.e-6
            x.add_(d,alpha=e)
            high = objective()
            x.add_(d,alpha=-2*e)
            low = objective()
            self.assertAlmostEqual(float((high-low)/(2*e)),float((x.grad*d).sum()),places=8)

    def test_persistent_regime(self):
        # Restrict dispatch to audio. A failure is evidence about future completion.
        actor = actor_for(23)
        with torch.no_grad():
            for a in actor.parameters():
                a.zero_()
            actor[-1].bias[2] = 20
        distribution = flow(actor,self.steps,True).detach().numpy()
        self.assertTrue(np.allclose(distribution.sum(1),1))
        ref = np.zeros(81)
        # Tier [0,1,0,0] has base-3 index 9.
        for p in [.9,.5]:
            ref[0] += .5*(1-p)**4
            ref[9] += .5*4*p*(1-p)**3
        ref[18] = 1-ref.sum()
        np.testing.assert_allclose(distribution,np.tile(ref,(64,1)),atol=1e-12)

    def test_policy_package(self):
        payload = json.loads((ROOT/"policy.json").read_bytes())
        state = json.loads((ROOT/"learning.json").read_bytes())
        expected = next(r for r in state["rows"] if r["seed"]==11 and r["tune"])
        net = deepcopy(self.g.network.net)
        actor = actor_for(payload["seed"])
        with np.load(io.BytesIO(base64.b64decode(payload["npz"])),allow_pickle=False) as z:
            actor.load_state_dict({k:torch.from_numpy(z[k]) for k in z if not k.startswith("net.")})
            weights = net.state_dict()
            weights.update({k[4:]:torch.from_numpy(z[k]) for k in z if k.startswith("net.")})
            net.load_state_dict(weights)
        self.assertEqual(train.checksum(net.state_dict().values()),expected["encoder_hash"])
        self.assertEqual(train.checksum(actor.state_dict().values()),expected["actor_hash"])
        truth = [z.double().numpy() for z in train.dictionary("cpu")[1]]
        u,_,_ = qualities(list(self.g.decoder.tiers()),truth)
        tests = {k:dataset(i) for i,k in enumerate(("seen","heldout"))}
        results = compare(self.g,net,actor,self.steps,11,tests,
                          torch.tensor(open_plans()[2])[None,:].repeat(64,1),torch.tensor(np.exp(-2*u)))
        for k,r in results.items():
            self.assertEqual(r["accuracy"],expected["results"][k]["accuracy"])
            for arm in ["initial","learned","greedy_actor","equal"]:
                for kind in ["soft","mode"]:
                    self.assertAlmostEqual(r[arm][kind],expected["results"][k][arm][kind],places=10)


if __name__=="__main__":
    unittest.main()
