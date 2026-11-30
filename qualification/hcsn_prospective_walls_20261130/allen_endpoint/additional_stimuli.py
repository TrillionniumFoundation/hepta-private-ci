"""Extract previously withheld current injection sweeps from each pinned public NWB."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile
import time
import urllib.request
import h5py
import numpy as np

ROOT=Path(__file__).resolve().parent
WORK=ROOT/'working/additional'
OLD=ROOT.parent/'allen_external/sources.json'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()

def choose(h,old):
    groups={key:[] for key in ('Noise 1','Noise 2','Long Square')}
    for key,g in h['stimulus/presentation'].items():
        seq=int(key.split('_')[-1])
        if seq in old or key not in h['analysis/spike_times'] or 'aibs_stimulus_name' not in g or 'aibs_stimulus_amplitude_pa' not in g:continue
        tag=g['aibs_stimulus_name'][()];name=tag.decode() if isinstance(tag,bytes) else str(tag)
        if name not in groups:continue
        amp=float(g['aibs_stimulus_amplitude_pa'][()])
        if not np.isfinite(amp) or (name=='Long Square' and amp<=0):continue
        groups[name].append((seq,amp,key,name))
    sq=sorted(groups['Long Square'],key=lambda r:(r[1],r[0]))
    selected=[row for name in ('Noise 1','Noise 2') for row in sorted(groups[name])[:2]]
    for j in np.linspace(0,len(sq)-1,min(len(sq),6)).round().astype(int):
        selected.append(sq[j])
    return selected

def extract(row):
    fileid=row['nwb_file_id'];donor=row['donor'];specimen=row['specimen'];prefix=WORK/f'{donor}-{specimen}'
    old={s['sweep'] for s in row['sweeps']};rec=dict(donor=donor,specimen=specimen,excluded_original_sweeps=sorted(old),nwb_file_id=fileid,nwb_sha256=row['nwb_sha256'],nwb_bytes=row['nwb_bytes'])
    for attempt in range(3):
        try:
            with tempfile.NamedTemporaryFile(prefix='allen-sweeps-',dir=WORK,suffix='.nwb') as f:
                path=Path(f.name)
                url=f'https://api.brain-map.org/api/v2/well_known_file_download/{fileid}?hcsnnewhuman=1'
                with urllib.request.urlopen(url,timeout=70) as response:
                    if response.status!=200:raise ValueError('incomplete NWB response')
                    for b in iter(lambda:response.read(1<<20),b''):f.write(b)
                f.flush()
                if path.stat().st_size!=row['nwb_bytes'] or sha(path)!=row['nwb_sha256']:raise ValueError('audit SHA differs')
                arrays={};metadata=[]
                with h5py.File(f.name) as h:
                    for i,(sweep,amp,key,name) in enumerate(choose(h,old)):
                        assert sweep not in old
                        sw=h['stimulus/presentation'][key];fs=float(sw['starting_time'].attrs['rate']);n=round(.005*fs)
                        if abs(n-.005*fs)>1e-7:raise ValueError('5ms sample conversion')
                        signal=sw['data'][:].astype('float64')
                        peak=np.max(signal[min(round(.5*fs),len(signal)//3):])
                        scales=np.array([1.,1e3,1e6,1e9,1e12])
                        factor=float(scales[np.argmin(abs(np.log(np.maximum(peak*scales,1e-70)/amp)))])
                        ratio=float(peak*factor/amp)
                        if not .5<ratio<2.1:raise ValueError(('units',name,sweep,ratio))
                        bins=len(signal)//n
                        avg=signal[:bins*n].reshape(-1,n).mean(1)*factor
                        st=h['analysis/spike_times'][key][:]
                        if np.any(st<0) or np.any(st>len(signal)/fs+.01):raise ValueError('time outside sweep')
                        ix=np.floor(st/.005+1e-10).astype(int);counts=np.bincount(ix[ix<bins],minlength=bins)
                        arrays[f'current{i}']=avg.astype('f4');arrays[f'counts{i}']=counts.astype('u2')
                        metadata.append(dict(stimulus=name,sweep=sweep,amplitude_pA=amp,native_to_pA=factor,positive_peak_ratio=ratio,sample_rate=fs,bins=bins,spikes=int(counts.sum())))
            if arrays:
                np.savez_compressed(prefix.with_suffix('.npz'),**arrays)
                rec.update(status='ok',sweeps=metadata,compressed_sha256=sha(prefix.with_suffix('.npz')))
            else:rec.update(status='no_additional_sweeps',sweeps=[])
            break
        except (OSError,ValueError) as e:
            if attempt==2:rec.update(status='unavailable',error=str(e)[:220])
            else:time.sleep(1)
    prefix.with_suffix('.json').write_text(json.dumps(rec,indent=1)+'\n')
    print(donor,rec['status'],len(rec.get('sweeps',[])),flush=True)
    return rec

if __name__=='__main__':
    WORK.mkdir(parents=True,exist_ok=True);source=json.loads(OLD.read_text())['records']
    with ThreadPoolExecutor(2) as pool:records=list(pool.map(extract,source))
    (ROOT/'additional_sources.json').write_text(json.dumps(dict(records=records,source_sha256=sha(OLD),protocol_sha256=sha(ROOT/'PROTOCOL.zh.md')),indent=1)+'\n')
