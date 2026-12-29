"""Offline identity and arithmetic checks of both independent confirmation cohorts."""
from confirm import *


def verify(source,authors=False):
    pin=(HERE.parent/'causal_newbooks_20261229/SOURCES.json') if authors else INDEX
    if authors:check(sha(pin.read_bytes())=='6bfbcd052fb4190e32652ace0e59e615b9c614b18c3e0f1efbb5d8e059599dfa','author roster')
    books=json.loads(pin.read_bytes())['books']
    report=json.loads((source/'report.json').read_bytes())
    check(report['third']==authors and len(books)==len(report['records'])==21 and report['actions']==0,'roster')
    check(report['parts']==7 and report['methods']==list(METHODS) and report['sizes']==list(SIZES),'axes')
    pieces=[]
    for j in range(report['parts']):
        with np.load(source/f'loss-{j:02}.npz',allow_pickle=False) as z:
            pieces.append(z['loss'])
    a=np.concatenate(pieces)
    check(digest(a)==report['loss'] and a.shape==(len(books),3,128 if authors else 48,5,10),'loss archive')
    for r,b in zip(report['records'],books,strict=True):
        check(r['id']==b['id'] and r['positions']==offsets(b,authors),'offsets')
    computed=describe(a)
    check(all(report[k]==v for k,v in computed.items()),'scores')
    edits=a[:,:,:,:,0]
    return dict(primary=report['primary'],full=report['whole'],windows=len(books)*a.shape[2],
                per_model_bytes=len(books)*a.shape[2]*320,
                edited_nll_256=edits[:,:,:,3].mean((0,2)).tolist(),
                final_lexical_gap=float(abs(edits-a[:,:,:,:,7]).max()),
                reran_models=False,actions=report['actions'])


if __name__=='__main__':
    for line in (HERE/'FREEZE.sha256').read_text().splitlines():
        h,name=line.split()
        check(sha((HERE/name).read_bytes())==h,name)
    print(json.dumps({k:verify(HERE/k,k=='authors') for k in ['slots','authors']},indent=2))
