"""Recompute all grouped scores, compare the two floating arms and check artifact bindings."""
from evaluate import *
import hashlib


def verify():
    r=json.loads((HERE/'RESULTS.json').read_bytes())
    s=json.loads((HERE/'STREAM.json').read_bytes())
    reference=json.loads((ONLINE/'LOCALITY.json').read_bytes())
    need(r['scale']==S and r['bound']==BOUND and r['arms']==ARMS,'version')
    kernel=hashlib.sha256((STEM/'q24_renewal.hepta').read_bytes()).hexdigest()
    need(s['hia']['source_sha256']==r['hia']['source_sha256']==kernel,'kernel')
    need(s['hia']['artifact_sha256']==r['hia']['artifact_sha256'],'same binary')
    need(s['steps']==21120 and s['boundary_grid']==65537 and s['hia']['pairs']==s['steps']*9+65537,'live')
    need(s['peak_file_gap']<1e-12 and s['peak_normalization']<1e-12,'live precision')
    need(set(r['groups'])==set(reference['groups']),'groups')
    files=[]
    for name,group in r['groups'].items():
        need(summarize(group['files'])==group['summary'],'aggregation')
        for f,g in zip(group['files'],reference['groups'][name]['files'],strict=True):
            need(f['blob']==g['blob'] and f['first'][0]==f['first'][1],'paired')
            for k in ('whole','initial','tail'):
                need(np.max(abs(np.subtract(f[k][2:],g[k][2:4])))<1e-11,'matching comparator')
            need(f['minimum']>=-71 and f['max_logit']<=BOUND and f['max_loss']<=2*BOUND,'bound')
            files.append(f)
    need(len({x['blob'] for x in files})==51,'coverage')
    need(sum(f['windows'] for f in files)*320==r['hia']['calls']==452160,'all')
    need(r['hia']['calls']*18==r['hia']['pairs'],'coordinates')
    return dict(files=len(files),test_bytes=sum((f['windows']+1)//2 for f in files)*320,
                peak_logit=max(f['max_logit'] for f in files),peak_loss=max(f['max_loss'] for f in files),
                **summarize(files))


if __name__=='__main__':
    print(json.dumps(verify(),indent=2,sort_keys=True))
