"""Run once using a single strict split replay. Output only three sets of aggregate counts."""
from gate import *
from fallback import check_fallback

def main(tau,work):
    work.mkdir(parents=True,exist_ok=True)
    def emit(name,value):
        payload=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
        (work/name).write_bytes(payload)
        assert payload==(D/name).read_bytes()
        print('PASS',name)
    emit('sources.json',audit_roles(tau))
    folds=split(tau)
    emit('fallback.json',check_fallback(tau,folds))
    emit('gate.json',evaluate(folds,prepare(tau)))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    work=Path(sys.argv[2])
    if work.exists() and any(work.iterdir()):raise ValueError('Use an empty result directory')
    main(Path(sys.argv[1]),work)
