"""External qualification is a strict read-only input, never supplied as a score table."""
import io
from pathlib import Path
import sys

from native import require, digest


# Bound after independent checks of the device transcript, all nine packets,
# the historical F32 forward and all 60 score rows. No caller-provided pins.
ATTESTED_RECEIPTS=frozenset({'50231aa2b6198c9ed85c0d7bdfcedaa3b3d7847a1ffc20a07f8b7deb76d0bbc4'})
CHRONO=Path(__file__).resolve().parent.parent/'chronology'
SOURCES={
    'price_transfer.py':'e41009fd1fff41027d5f46827417e821142abd4f74ba1ce4607cd7380fecc047',
    'bi5_r13.py':'085282f586baa04e1ef458543904984af3e2726591f012102c81e144ee8cd115',
    'check_bi5.py':'e7b83a338bc9b59673c88f22bb0271b006ecab7c9c26678ac9f81dda509f642e',
    'PRICE_LOCK.md':'29003d43c28efa6054c26ecb73a261f5a826db24f38eede71ce571b990203e92',
}


def assess(ref,c,factors,proposal,folder):
    if folder is None:
        return dict(status='UNAVAILABLE',reason='NO_FROZEN_FORWARD_RECEIPT',
                    passes=None,metrics=None)
    raw=(folder/'price20_receipt.json').read_bytes()
    require(digest(raw) in ATTESTED_RECEIPTS,'UNATTESTED_NEW_DAY')
    for name,pin in SOURCES.items():
        require(digest((CHRONO/name).read_bytes())==pin,'NEW_DAY_EVALUATOR')
    sys.path.insert(0,str(CHRONO))
    import price_transfer as ft
    from price_transfer import np
    import json
    doc=json.loads(raw)
    receipt=doc['receipt']
    require(receipt['verified_after'] is True and receipt['request']==ft.REQUEST_SHA and
            receipt['base']==ft.BASE_SHA and receipt['parent']==ft.PARENT_SHA and
            receipt['adapter']==digest(c.a.raw) and receipt['rows']==204,'DEVICE_BINDING')
    support=ft.SUPPORT
    reduced={name:(delta[support],scale) for name,(delta,scale) in factors.items()}
    for delta,_ in factors.values():
        require(np.all(np.isin(np.flatnonzero(delta),support)),'CACHE_SUPPORT')
    all_metrics={}
    for day,clocks in ((11,'YWXZ'),(14,'YWXZA')):
        cache=(folder/f'price20_{day}.npz').read_bytes()
        require(digest(cache)==doc['arrays'][str(day)],'HIDDEN_CACHE_BINDING')
        states,_=ft.raw_day(folder/'ticks',day,clocks)
        if day==11:old=ft.source_check(ref,states)
        with np.load(io.BytesIO(cache),allow_pickle=False) as opened:
            for key,(panel,anchors,labels) in states.items():
                pred,observed,_=ft.predict(opened,key,panel,anchors,c,reduced)
                if day==11:
                    require(np.max(abs(old[key]-observed))<1e-4 and
                            np.array_equal(old[key].argmax(1),observed.argmax(1)),'OLD_SCORE_DRIFT')
                    if key=='Y':
                        m=c.a.day==c.a.days[-1]
                        require(np.array_equal(c.a.y[m],labels),'OLD_CLASS_DRIFT')
                        for arm,(delta,scale) in factors.items():
                            z=c.a.Hcur[m]@(c.a.w-c.a.p+scale*(c.A+delta))+c.a.bias
                            require(np.max(abs(z-pred[arm]))<1e-4,'OLD_EDIT_DRIFT')
                else:
                    rows=ft.metrics(key,labels,pred)
                    require(len(rows)==12,'ARM_COVERAGE')
                    all_metrics[key]={r['arm']:r for r in rows}
    y=all_metrics['Y']
    return dict(status='VERIFIED',proposal=proposal,receipt_sha256=digest(raw),
                passes=qualify(y,proposal),metrics=all_metrics)


def qualify(y,proposal):
    if proposal is None:return False
    row=y[proposal]
    return (row['flips_all']==0 and row['known']>0 and row['pairs']>0 and
            all(row[k]<y['source'][k] for k in ('nll','pair_loss')) and
            not any(all(y[n][k]<row[k] for k in ('nll','pair_loss'))
                    for n in ('external_quarter','external_eighth')))
