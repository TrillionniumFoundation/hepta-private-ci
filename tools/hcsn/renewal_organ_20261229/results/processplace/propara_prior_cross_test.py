"""Verify three independent training group totals and all comparable pairs."""
import json,os,sys
from pathlib import Path
from propara_grid import sha,check,write,jsonb
from propara_prior_cross import count
from process_place_eval import MODES,PAIRS,LOCK,predict
from process_place_window_eval import MODES as W,PAIRS as WP,predict as short
from process_place_bounded_eval import MODES as L, PAIRS as LP, predict as bounded
def test(train):
    raw=train.read_bytes();check(sha(raw)==LOCK,"training")
    data=list(map(json.loads,raw.splitlines()))
    order=list(enumerate([dict(participants=r['participants'],sentence_texts=r['sentence_texts'])for r in data]))
    gt=[r['states']for r in data]
    output={}
    for name,arms,pairs,model in [('process_place',MODES,PAIRS,predict),('process_place_bounded',L,LP,bounded),('process_place_window',W,WP,short)]:
        ref=json.loads(Path(name+'_train.json').read_bytes())
        pred={k:[model(r,k)for _,r in order]for k in arms}
        for k in arms:
            check(ref['arms'][k]['output_sha256']==sha(b''.join(jsonb(v)for v in pred[k])),'frozen prediction')
        g=count(order,pred,gt,pairs)
        for key in ('prior','prior_cross','prior_other','prior_same','prior_any_cross'):
            for field in ('n','hits','pairs'):
                check(g[key][field]==ref['strata'][key][field],"group accounting")
        output[name]=g
    return dict(scope="training only",matched_prediction_digests=31,matched_sets=15,groups=output)
if __name__=='__main__':
    os.umask(0o077)
    print(write(Path(sys.argv[2]),jsonb(test(Path(sys.argv[1])))))