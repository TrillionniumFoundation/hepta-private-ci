"""Hash-pinned read-only quote recovery, then paired dense-state Bellman tests."""
import sys,io,json,hashlib,importlib.util,datetime as dt,bisect
from pathlib import Path
import numpy as np
from dense_encoding import dense_encodings,dense_features
from run import SOURCE,sha
import kernel

CONTRACT='55917dd1a1f158b9ef927d70b0c9f1f9d8d7065eddba0cf01f2307df7ad7a24d'
MERGED='8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'

def recover(root,contract_file,raw,anchors):
    code=contract_file.read_bytes();assert sha(code)==CONTRACT
    spec=importlib.util.spec_from_file_location('dense_source_contract',contract_file)
    contract=importlib.util.module_from_spec(spec);sys.modules[spec.name]=contract;spec.loader.exec_module(contract)
    merged=(root/'merged.json').read_bytes();assert sha(merged)==MERGED
    metadata=json.loads(merged)['files']
    cache={};receipts={};histories=[]
    for relative,anchor in zip(raw,anchors,strict=True):
        assert relative[-1,0]==0 and np.all(relative[:,0]<=0)
        row=relative.copy();row[:,0]+=anchor
        lo,hi=int(row[0,0]),int(row[-1,0]);groups=[]
        for hour in range(lo//3600000,hi//3600000+1):
            if hour not in cache:
                key=dt.datetime.fromtimestamp(hour*3600,dt.timezone.utc).strftime('%Y-%m-%d-%H.bi5')
                data=(root/'ticks'/key).read_bytes()
                expected=metadata[key]['sha'];assert sha(data)==expected
                ticks,receipt=contract.decode_hour(data,hour*3600000)
                cache[hour]=contract.group_timestamps(ticks);receipts[key]=receipt
            groups.extend(cache[hour])
        times=[g.event_ms for g in groups]
        subset=groups[bisect.bisect_left(times,lo):bisect.bisect_right(times,hi)]
        assert len(subset)>=24 and not any(g.ambiguous for g in subset)
        assert max(np.diff([g.event_ms for g in subset]))<=30000
        restored=np.array([[g.event_ms,g.bid_int,g.ask_int]for g in contract.select_history(subset,hi)],dtype=np.int64)
        assert np.array_equal(row,restored)
        history=np.array([[g.event_ms,g.bid_int,g.ask_int]for g in subset],dtype=np.int64)
        assert history[0,0]==lo and history[-1,0]==hi
        histories.append(history)
        # Inputs are chronological. Keep at most two decoded hours in memory.
        for old in list(cache):
            if old<hi//3600000-1:del cache[old]
    return histories,receipts

def main():
    cfg=json.load(sys.stdin);root=Path(cfg['workspace']);b=(root/'private.npz').read_bytes();assert sha(b)==SOURCE
    a=np.load(io.BytesIO(b),allow_pickle=False)
    merged=Path(cfg['cache'])/'merged'
    histories,receipts=recover(merged,merged/'public_tick_contract.py',a['raw'],a['anchor'])
    result,normal,changes,values=dense_encodings(a['raw'],a['anchor'],a['ix']%4,a['part']=='B',histories)
    # Independent single-row evaluations test absence of across-row state leakage.
    probes=[0,31,223,224,452,934]
    for i in probes:
        one=dense_features(histories[i])
        assert all(np.array_equal(one[k],values[k][i])for k in one)
    audit={'source':SOURCE,'contract_sha':CONTRACT,'merged_sha':MERGED,
           'retrospective':True,'window_policy':'exact original first and last timestamp',
           'reproduced_sparse_rows':len(histories),'single_row_locality_probes':len(probes),
           'source_hour_files':len(receipts),'source_records':sum(x['records']for x in receipts.values()),
           'source_manifest_sha':sha(json.dumps(receipts,sort_keys=True,separators=(',',':')).encode()),
           'rows':{},'representation_dimensions':{k:v.shape[1]for k,v in result.items()}}
    for p in 'BCF':
        mask=a['part']==p;lens=np.array([len(h)for h in histories])[mask]
        audit['rows'][p]={'n':int(mask.sum()),'ticks_quantiles':np.quantile(lens,[0,.25,.5,.75,1]).tolist(),
           'changes':{k:{'changed_rows':int((v[mask]>1.e-10).sum()),'median_absolute_max_change':float(np.median(v[mask]))}for k,v in changes.items()}}
    out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=True,mode=0o700)
    (out/'dense_audit.json').write_text(json.dumps(audit,sort_keys=True,separators=(',',':')))
    np.savez(out/'dense_representations.npz',ix=a['ix'],**result)
    # Keep recovered inputs private on their original host. This is a state checkpoint only.
    np.savez(out/'dense_normalization.npz',**{k+'_'+f:v for k,o in normal.items()for f,v in o.items()})
    print('DENSE_AUDIT',json.dumps(audit,sort_keys=True,separators=(',',':')),flush=True)
    kernel.encodings=lambda *unused:(result,normal)
    sys.stdin=io.StringIO(json.dumps(cfg));kernel.main()

if __name__=='__main__':main()
