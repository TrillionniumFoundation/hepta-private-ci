"""Rebuild all bound five-millisecond waveform arrays from the original Allen NWB responses."""
import argparse
import concurrent.futures
import hashlib
import io
import json
from pathlib import Path
import tempfile
import time
import urllib.request
import zipfile

import h5py
import numpy as np

ROOT=Path(__file__).resolve().parent.parent


def digest(path):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()


def put_npz(path, arrays):
    temp=path.with_suffix('.tmp')
    with temp.open('wb') as fp:
        np.savez_compressed(fp,**arrays)
    temp.replace(path)
    return digest(path)


def version(h):
    pairs=h.get('general/generated_by')
    if pairs is None:return (0,0)
    names=[v.decode() if isinstance(v,bytes) else str(v) for v in pairs]
    for k,v in zip(names[::2],names[1::2]):
        if k=='version':return tuple(map(int,v.split('.')[:2]))
    return (0,0)


def raw_panel(family,role,source,earlier=None):
    dest=ROOT/family/'working'/role;dest.mkdir(parents=True,exist_ok=True)
    canonical_src=json.loads(source.read_text())['records']
    extra=family=='allen_drive'
    currents={r['donor']:r for r in json.loads(earlier.read_text())['records']} if earlier else {}
    def extract(row):
        donor=row['donor'];specimen=row['specimen'];prefix=dest/f'{donor}-{specimen}'
        ready=prefix.with_suffix('.json')
        if ready.is_file():
            r=json.loads(ready.read_text())
            assert digest(prefix.with_suffix('.npz'))==r['data_sha256']
            return r
        original=currents.get(donor,row)
        meta={r['sweep']:r for r in original['sweeps']}
        url=f"https://api.brain-map.org/api/v2/well_known_file_download/{row['nwb_file_id']}?hc=voltage-rebuild"
        for attempt in range(4):
            try:
                with tempfile.TemporaryFile() as fp:
                    with urllib.request.urlopen(url,timeout=100) as incoming:
                        for chunk in iter(lambda: incoming.read(1<<20),b''):fp.write(chunk)
                    assert fp.tell()==row['nwb_bytes'];fp.seek(0)
                    assert hashlib.file_digest(fp,'sha256').hexdigest()==row['nwb_sha256'];fp.seek(0)
                    arrays={};cur_arrays={};info=[];truth={}
                    with h5py.File(fp) as h:
                        pipe=version(h)
                        for i,sw in enumerate(row['sweeps']):
                            num=sw['sweep'];s=h['stimulus/presentation'][f'Sweep_{num}'];v=h['acquisition/timeseries'][f'Sweep_{num}']
                            rate=float(v['starting_time'].attrs['rate']);per=round(.005*rate);n=sw['bins'];assert rate==sw['sample_rate'] and len(v['data'])//per==n
                            raw=s['data'][:].astype(float);factor=meta[num].get('native_to_pA')
                            if factor is None:
                                amp=float(np.asarray(s['aibs_stimulus_amplitude_pa'][()]).reshape(-1)[0])
                                peak=np.max(raw[min(round(.5*rate),len(raw)//3):])
                                factors=np.array([1.,1e3,1e6,1e9,1e12]);factor=float(factors[np.argmin(abs(np.log(np.maximum(peak*factors,1e-70)/amp)))])
                            current=(raw[:n*per].reshape(n,per).mean(1)*factor).astype('f4')
                            t=np.asarray(h[f'analysis/spike_times/Sweep_{num}'],float);ix=np.floor(t/.005+1e-10).astype(int)
                            keep=(ix>=0)&(ix<n);count=np.bincount(ix[keep],minlength=n).astype('u2')
                            factor_v=1000.*(float(v['data'].attrs['conversion']) if pipe>=(1,1) else 1.)
                            voltage=np.median(v['data'][:n*per].astype(float).reshape(n,per),axis=1)*factor_v
                            arrays[f'v{i}']=voltage.astype('f4');arrays[f'i{i}']=current;arrays[f'n{i}']=count
                            cur_arrays[f'current{i}']=current;cur_arrays[f'counts{i}']=count
                            truth[str(num)]=t[keep].tolist()
                            info.append(dict(sweep=num,stimulus=sw['stimulus'],bins=n,voltage_factor_to_mV=factor_v,baseline_mV=float(np.median(voltage[:10])),sample_rate=rate))
                break
            except (OSError,ValueError,AssertionError):
                if attempt==3:raise
                time.sleep(2+attempt)
        current_bytes=io.BytesIO();np.savez_compressed(current_bytes,**cur_arrays)
        ch=hashlib.sha256(current_bytes.getvalue()).hexdigest()
        vh=put_npz(prefix.with_suffix('.npz'),arrays)
        expected=row.get('data_sha256')
        if expected is not None and vh!=expected:
            raise ValueError(f'Bound voltage/current NPZ differs for {donor}: {vh}, {expected}; original current {ch}, {row.get("source_current_sha256")}')
        if extra and ch!=row['compressed_sha256']:
            raise ValueError(f'Pre-existing additional current/curated counts differ for {donor}: {ch}')
        out=dict(donor=donor,specimen=specimen,split=row.get('split','external'),status='ok',pipeline_version=pipe,nwb_file_id=row['nwb_file_id'],
                 nwb_bytes=row['nwb_bytes'],nwb_sha256=row['nwb_sha256'],source_current_sha256=row.get('source_current_sha256',ch),sweeps=info,data_sha256=vh)
        (dest/f'{donor}.seconds.json').write_text(json.dumps(dict(nwb_sha256=row['nwb_sha256'],events=truth)))
        ready.write_text(json.dumps(out,indent=2)+'\n');print(family,role,donor,len(info),vh,flush=True)
        return out
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        records=list(ex.map(extract,canonical_src))
    if extra:
        a=ROOT/family/'external-sources.json';a.write_text(json.dumps(dict(parent_manifest_sha256=digest(source),sealed_sha256=digest(ROOT/family/'seal.json'),disjoint_sweeps=sum(len(r['sweeps']) for r in records),records=records),indent=2)+'\n')
        people={str(r['donor']):json.loads((dest/f"{r['donor']}.seconds.json").read_text()) for r in records}
        (ROOT/family/'exact-spikes.json').write_text(json.dumps(dict(parent=digest(a),people=people),separators=(',',':'))+'\n')
    return records


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('panels',nargs='*',default=['external','additional','development']);a=p.parse_args()
    for panel in a.panels:
        if panel=='additional':raw_panel('allen_drive','external',ROOT/'allen_endpoint/additional_sources.json')
        elif panel=='external':raw_panel('allen_voltage','external',ROOT/'allen_voltage/external-sources.json',ROOT/'allen_external/sources.json')
        elif panel=='development':raw_panel('allen_voltage','development',ROOT/'allen_voltage/development-sources.json')
        else:raise ValueError(panel)
