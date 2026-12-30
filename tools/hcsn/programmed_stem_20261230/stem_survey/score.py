"""Apply sealed scores to the disjoint target survey."""
from task import *
def assess(info,target):
    if info['order'] is None:return dict(rejected=True,n=len(target))
    bounds=np.asarray(info['limits'])
    admitted=bounds[:,0]==bounds[:,1]
    wrong=(target<bounds[:,0])|(target>bounds[:,1])
    metrics={}
    for k,p in info['predictions'].items():
        x=abs(np.asarray(p)-target)
        metrics[k]=[int((x==0).sum()),int(x.sum()),int(x.max())]
    return dict(rejected=False,n=len(target),order=info['order'],received=info['received'],
              integral=info['integral'],max_score_error=info['max_score_error'],
              physical_algebra_diff=info['native_formula_changes'],
              certified=int(admitted.sum()),certified_wrong=int((wrong&admitted).sum()),
              outside=int(wrong.sum()),width_sum=int((bounds[:,1]-bounds[:,0]).sum()),
              metrics=metrics)
def score():
    verify()
    for p,h in json.loads(Path('FREEZE.json').read_bytes()).items():assert digest(Path(p).read_bytes())==h
    out=json.loads(Path('DECISIONS.json').read_bytes())
    gold=json.loads(Path('TARGETS.json').read_bytes())
    epochs={}
    for y in YEARS:
        info=out['years'][str(y)]
        phases={name:assess(obj,np.asarray(gold[str(y)])) for name,obj in info['arms'].items()}
        epochs[str(y)]=dict(final=info['final'],windows=info['windows'],phases=phases)
    return dict(freeze=digest(Path('FREEZE.json').read_bytes()),epochs=epochs,shadow=out['shadow'])
if __name__=='__main__':save('RESULTS.json',score())
