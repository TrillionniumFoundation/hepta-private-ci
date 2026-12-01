"""Read each metadata-locked NWB, retain original QC and independently reconstruct landmarks and 10-ms midpoints."""
from pathlib import Path
import gzip,hashlib,json,sys,argparse,warnings
import h5py
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'upstream'));sys.path.insert(0,str(HERE.parent/'fractional-telemetry'))
from force_acquire import extract,pipeline_version
from coarsened_data import scan
from midpoints import sweep


def dump(path,data):
    b=json.dumps(data,separators=(',',':'),allow_nan=False).encode();tmp=path.with_suffix('.writing');tmp.write_bytes(gzip.compress(b,mtime=0));tmp.replace(path)


def process(path,source):
    metadata,_=extract(path);rows=[];mids=[];max_error=0.;prefix=np.zeros(3,int)
    with h5py.File(path) as f:
        ver=pipeline_version(f)
        for sw in metadata['sweeps']:
            r,fr=scan(f,sw,ver,history=True);prefix+=fr
            key='Sweep_'+str(sw['sweep']);g=f['acquisition/timeseries'][key];v=np.asarray(g['data'],float)*sw['nwb_voltage_to_mV'];fs=float(g['starting_time'].attrs['rate']);sp=f['analysis/spike_times'][key][:]
            own,mid=sweep(v,fs,round(sw['steady_start_rel_s']*fs),round(sw['steady_end_rel_s']*fs),sw['measured_pA'],sw['sweep'],sp)
            aa=np.array(r);bb=np.array(own);assert aa.shape==bb.shape
            if len(r):max_error=max(max_error,float(np.max(abs(aa-bb))))
            assert max_error<1e-8
            rows.extend(r);mids.extend(mid)
    return dict(source=source,qc=metadata,rows=rows,mid=mids,prefix_hits=prefix.tolist(),independent_extractor_max_abs=max_error)

def run(census,cache,outdir):
    outdir.mkdir(exist_ok=True,parents=True);out={}
    for item in json.loads(census.read_bytes())['ordered']:
        if item['role']!='primary':continue
        d=str(item['donor']);raw=cache/(d+'.nwb');meta=cache/(d+'.download.json');done=cache/(d+'.observed.json.gz')
        if done.exists():r=json.load(gzip.open(done))
        else:
            h=json.loads(meta.read_bytes());assert h['specimen']==item['specimen'] and h['nwb_file_id']==item['nwb_file_id']
            with raw.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==h['sha256']
            r=process(raw,h);dump(done,r)
        out[d]=r;print(item['rank'],d,r['qc']['eligible'],len(r['rows']),r['prefix_hits'],flush=True)
    assert len(out)==24;dump(outdir/'landmarks.json.gz',out)
    manifest={d:dict(source=r['source'],original_waveform_qc_pass=r['qc']['eligible'],reason=r['qc']['reason'],waveform_rows_by_lag=r['qc']['rows_by_lag'],sweeps=r['qc']['sweeps'],selected_windows=len(r['rows']),prefix_hits_1_5_20ms=r['prefix_hits'],independent_extraction_max_abs=r['independent_extractor_max_abs']) for d,r in out.items()}
    (outdir/'waveform-manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('census','cache','outdir'):p.add_argument(k,type=Path)
    run(**vars(p.parse_args()))
