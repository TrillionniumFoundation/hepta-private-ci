"""Identify any selected PCG/direct head whose reported counts agree yet full-domain labels differ."""
from judge import *
def compare(args):
    q=read_json('judge')
    trained=read_json('fit')['results']
    data=Material(args.work,GROUPS)
    contrasts=[]
    found=[]
    for origin,group in q['keys'].items():
        for scope in ('jump','all'):
            for policy in ('open','guard'):
                result=group[scope]
                a,b=[q['models'][result[k][policy]] for k in ('direct','cg')]
                record=dict(origin=origin,scope=scope,policy=policy,counts=a['groups']==b['groups'],
                         labels=a['pred_sha']==b['pred_sha'],weights=result['direct'][policy]==result['cg'][policy])
                contrasts.append(record)
                if record['labels']:continue
                fit=trained[origin][scope]
                dt,ct=[decoded(fit['heads'][k][str(fit['selected'][k][policy])]) for k in ('direct','cg')]
                obs=[{},{}]
                for k in GROUPS:
                    H,y=data.data(k,origin)
                    for j,W in enumerate((dt,ct)):obs[j][k]=assess(H,y,W)[1]
                    ii,jj=np.nonzero(obs[0][k]!=obs[1][k])
                    for i,j in zip(ii,jj):
                        x=H[i,j]
                        logits=[score(x[None,:],W).astype('f4')[0] for W in (dt,ct)]
                        chosen=[int(item[k][i,j]) for item in obs]
                        assert [int(z.argmax()) for z in logits]==chosen
                        found.append(dict(group=k,row=int(data.arrays[k]['ids'][i]),slot=int(j),choices=chosen,
                             target_as_stored=int(y[i,j]),float32_logits=[z.tolist() for z in logits],
                             weight_max_difference=float(np.max(np.abs(dt-ct)))))
                assert [canonical(z) for z in obs]==[a['pred_sha'],b['pred_sha']]
    return dict(contrasts=contrasts,disagreements=found)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=CLI().parse_args()
    emit('compare',compare(a),a.verify)
