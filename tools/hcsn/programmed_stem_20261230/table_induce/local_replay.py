"""Reuse the identical validation and prior-reader checks for the extra condition."""
from local import refine,ROOT,sha256,json,need,LOCAL
from replay import synthetic,replay,wtq,tarfile,io,TRAIN,HEADER


def run():
    b=(ROOT/'LOCAL_PLAN.json').read_bytes()
    need(b==(json.dumps(refine(),indent=1,sort_keys=True)+'\n').encode())
    cfg=json.loads(b)
    feedback=synthetic(cfg,False)
    validation=synthetic(cfg,True)
    archive=wtq.SOURCE.read_bytes()
    need(sha256(archive).hexdigest()==wtq.PIN)
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as ar:
        groups={k:replay(cfg,ar,k) for k in ('diagnostic','confirm',TRAIN)}
    return dict(schema='hepta.table_induce.extra.v1',supplementary=True,
        lock=sha256(LOCAL).hexdigest(),plan=sha256(b).hexdigest(),
        feedback=feedback,synthetic=validation,all_natural_reanalysis=groups,
        arms=HEADER,seats=['n','eligible','attempt','changed','gain','loss'],
        wtq_source=wtq.PIN,authority='DENY_ALL',external_actions=0,sql_execution=False)


if __name__=='__main__':
    print(json.dumps(run(),indent=1,sort_keys=True))
