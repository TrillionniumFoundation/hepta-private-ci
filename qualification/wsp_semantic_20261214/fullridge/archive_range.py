"""Read only already-used split/date/anchor metadata from bound R17/R16 files."""
import hashlib,io,json,sys,datetime as dt
from pathlib import Path
import numpy as np
SOURCE='0f24be9610e2a9d1874c5edccb56dfae4341274d631a7d6566885c47d9773f25'
MERGED='8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'
def pin(path,sha):
    b=path.read_bytes();assert hashlib.sha256(b).hexdigest()==sha;return b
def utc(ms):
    return dt.datetime.fromtimestamp(int(ms)/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def main():
    cfg=json.load(sys.stdin)
    with np.load(io.BytesIO(pin(Path(cfg['workspace'])/'private.npz',SOURCE)),allow_pickle=False)as a:
        ix=a['ix'].copy();anchor=a['anchor'].copy();day=a['day'].copy();part=a['part'].copy()
        valid=a['y'][:,0]>=0
    root=Path(cfg['cache'])/'merged';doc=json.loads(pin(root/'merged.json',MERGED))
    slots=[s for h in doc['days']for s in h['slots']]
    assert np.array_equal(anchor,np.array([slots[int(i)]['state']['anchor_ms']for i in ix]))
    result=dict(schema='hepta.wsp.used-archive-range.v1',source_npz_sha256=SOURCE,merged_sha256=MERGED,
        scope='Already-used B/C/F metadata only; no F-external quote or label evaluation.',
        partitions={})
    for name in 'BCF':
        mask=part==name;dates=sorted(set(day[mask].tolist()))
        assigned=sorted({h['day']for h in doc['days']if h['part']==name})
        rows=np.flatnonzero(mask);last=int(rows[np.argmax(anchor[rows])])
        observed=np.flatnonzero(mask&valid);last_valid=int(observed[np.argmax(anchor[observed])])
        def endpoint(i):
            state=slots[int(ix[i])]['state'];horizon=int(state['horizon_sec'])
            return dict(anchor_utc=utc(anchor[i]),horizon_seconds=horizon,
                state_anchor_plus_horizon_utc=utc(int(anchor[i])+1000*horizon),
                label_available=bool(valid[i]),
                actual_observed_settlement_quote_utc=None,
                actual_quote_time_note='The used NPZ and public state metadata do not retain the observed settlement-quote timestamp. This field is not inferred from the nominal horizon.')
        result['partitions'][name]=dict(input_rows=int(mask.sum()),valid_labels=int((mask&valid).sum()),
            assigned_dates=assigned,assigned_first=assigned[0],assigned_last=assigned[-1],
            valid_input_dates=dates,input_first=dates[0],input_last=dates[-1],
            assigned_dates_without_valid_input=sorted(set(assigned)-set(dates)),
            first_anchor_utc=utc(anchor[mask].min()),last_input=endpoint(last),last_available_label=endpoint(last_valid))
    cdates=set(day[part=='C']);fdates=set(day[part=='F']);shared=sorted(cdates&fdates)
    later=(part=='F')&~np.isin(day,list(cdates));later_dates=sorted(set(day[later].tolist()))
    result.update(shared_C_F_input_dates=shared,F_later=dict(first_date=later_dates[0],last_date=later_dates[-1],
        dates=later_dates,input_rows=int(later.sum()),valid_labels=int((later&valid).sum()),
        first_anchor_utc=utc(anchor[later].min()),last_anchor_utc=utc(anchor[later].max()),
        rule='Keep F input rows whose calendar date is absent from C.'))
    result['available_metadata_filenames']=[p.name for p in root.iterdir()if p.is_file()and
        any(k in p.name for k in ['target','future','settle','sealed','plan','driver','extract'])]
    output=Path(cfg['output']);assert not output.exists();output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)
if __name__=='__main__':main()

