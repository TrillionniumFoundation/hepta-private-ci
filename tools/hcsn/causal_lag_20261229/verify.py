"""Loss-array reconstruction and gate arithmetic. Does not open any books."""
from trial import *


def restore(folder):
    parts=[]
    for i in range(7):
        with np.load(folder/f'loss-{i:02}.npz',allow_pickle=False) as f:
            x=f['loss']
            check(x.dtype==np.float64 and x.shape==(3,3,2,128,4,7),'part')
            parts.append(x)
    return np.concatenate(parts)


def verify(folder,split):
    if split:
        with np.load(folder/'results.npz',allow_pickle=False) as a:
            for i,b in enumerate(np.split(a['loss'],7)):
                with (folder/f'loss-{i:02}.npz').open('xb') as f:np.savez_compressed(f,loss=b)
    data=restore(folder)
    r=json.loads((folder/'summary.json').read_bytes())
    check(r['sha256']==digest(data) and r['shape']==list(data.shape),'metric stream')
    check(list(ARMS)==r['arms'] and list(SIZES)==r['sizes'] and list(LAGS)==r['lags'],'axes')
    check([x['id'] for x in r['books']]==[x['id'] for x in BOOKS],'sources')
    check(all(x['unique_windows']==N and x['aligned_duplicate_prefixes']==0
              and x['peak_regret']<=np.log(2)+1e-10 for x in r['books']),'audit')
    check(sha((ROOT/'windows.json').read_bytes())==sha((json.dumps(roster(),indent=2)+'\n').encode()),'sample')
    check(all(v==r[k] for k,v in compare(data).items()),'summary')
    summary=data[:,:,:, :,3,:].mean(3)
    print(json.dumps(dict(primary=r['primary'],stronger=r['stronger'],windows=21*N,
          delta_vs_parent=(summary[:,:,0,0]-summary[:,:,0,4]).mean(0).tolist(),
          formula_error=float(np.max(abs(data[:,:,0]-data[:,:,1]))),
          reran_models=False,external_actions=0)))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path,nargs='?',default=ROOT/'results')
    p.add_argument('--split',action='store_true')
    a=p.parse_args()
    verify(a.directory,a.split)
