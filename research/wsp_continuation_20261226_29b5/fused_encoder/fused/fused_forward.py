"""Read-only exact-shape reuse for E6 parent/Direct/Adam predictors.
No affine delta, reduced head, batching across models, or cross-call cache.
The caller must validate immutable common encoder/representation/belief inputs.
"""
import copy,json

class SharedRepresentationForward:
    def __init__(self,np,actors,counts):
        self.np,self.actors,self.counts=np,actors,counts
        self.labels=('e6','direct','adam')
        if set(actors)!=set(self.labels):raise ValueError('THREE_FIXED_MODELS')
        p=actors['e6']
        def protected(a):
            obj=copy.deepcopy(a.artifact)
            for i in range(3):obj['network']['w2'][i]=None;obj['network']['b2'][i]=None
            return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)
        common=protected(p)
        for name in self.labels:
            a=actors[name]
            if type(a) is not type(p) or a.family!='renewal' or protected(a)!=common:raise ValueError('COMMON_ORIGINAL_REPRESENTATION_REQUIRED')
            if any(x.flags.writeable for x in list(a.network.values())+list(a.tables.values())+[a.mask,a.confusion]):raise ValueError('READ_ONLY_ARRAYS_REQUIRED')
            for k in ('w1','b1'):
                if a.network[k].tobytes(order='C')!=p.network[k].tobytes(order='C'):raise ValueError('ENCODER_WORDS_DIFFER')
            if a.network['w2'].shape!=(4,48) or a.network['w1'].shape!=(48,85):raise ValueError('ORIGINAL_HEAD_SHAPES')
            if a.network['w2'][3].tobytes()!=p.network['w2'][3].tobytes() or a.network['b2'][3].tobytes()!=p.network['b2'][3].tobytes():raise ValueError('BELIEF_WORDS_DIFFER')
    def predict_all(self,public,state):
        np=self.np;parent=self.actors['e6'];n=parent.network
        self.counts['fused_group_attempts']+=1
        mass,bank,pub=parent.represent(public,state)
        self.counts['fused_representation_returns']+=1
        hidden=np.tanh(n['w1'] @ np.r_[pub,mass,bank]+n['b1'])
        self.counts['fused_encoder_returns']+=1
        results={}
        for label in self.labels:
            actor=self.actors[label];n=actor.network
            out=n['w2'] @ hidden+n['b2']
            self.counts['fused_head_returns']+=1
            p=float(actor.sigmoid(out[3]))
            results[label]=dict(q=[0.,*out[:3].tolist(),1-2*p,2*p-1],
                belief=p,mass=mass.tolist(),bank=bank.tolist(),logit=float(out[3]))
            self.counts['fused_full_prediction_returns']+=1
        self.counts['fused_group_returns']+=1
        return results
