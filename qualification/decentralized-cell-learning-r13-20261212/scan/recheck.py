"""Forward all 48 v2 check candidates. Separately exercise locked selections on test."""
from common import *
import argparse, multiprocessing
def payloads():
    paths={}
    for r in read(T/'MANIFEST.json')['entries']:
        if r['mode']=='evidence_ref':
            paths[r['path']]=V/r['evidence_path']
        if r['mode']=='payload':
            paths[r['path']]=T/'payload'/r['path']
    return paths
FILES=payloads()

def group(p):
    d=npz(E/p)
    return {k:{f:d[k+'_'+f] for f in 'xy'} for k in PART}
def compare(a,p,expected):
    stats={}
    for k in PART:
        y=a[k]['y']
        stored=np.load(expected[k],allow_pickle=False)
        require(np.array_equal(p[k],stored),str(expected[k]))
        stats[k]=int(rows_ok(y,p[k]).sum())
    return stats
def run_check(t):
    a=group('checks.npz')
    base=npz(W/'model.npz')
    rel=t.relative_to(T/'payload').parent
    info=read(E/rel/'metadata.json')
    m=restore(base,npz(t))
    h=canonical(m)
    changes=sum(int(np.count_nonzero(base[k]!=m[k])) for k in m)
    require(h==info['params_sha256'] and changes==info['n_changed'],str(rel))
    p=pred(reference(),m,a)
    correct=compare(a,p,{k:FILES[str(rel/f'check_{k}_prediction.npy')] for k in PART})
    require(all(correct[k]==round(info[k]['em_child']*info[k]['n']) for k in PART),str(rel))
    report={'model':h,'changes':changes,'predictions':canonical(p),'correct':correct}
    print(rel,correct,flush=True)
    return str(rel),report

def run_test(t):
    path,r=t
    a=group('test_data.npz')
    base=npz(W/'model.npz')
    m=restore(base,npz(V/r['delta']))
    h=canonical(m)
    require(h==r['canonical_sha256'],path)
    ref=reference()
    p=pred(ref,m,a)
    root=V/Path(r['delta']).parent
    prefix='published_edit_' if path=='published_edit' else ''
    correct=compare(a,p,{k:root/f'{prefix}test_{k}_prediction.npy' for k in PART})
    out={'model':h,'predictions':canonical(p),'correct':correct}
    if path.startswith('bp_'):
        info=read(root/'final_test.json')
        require(h==info['params_sha256'] and all(correct[k]==round(info[k]['em_child']*info[k]['n']) for k in PART),path)
        fit=npz(E/('train_'+root.name+'.npz'))
        train=ref.forward(m,fit['x']).argmax(-1)
        require(np.array_equal(train,np.load(root/'training_prediction.npy',allow_pickle=False)),path+'/train')
        out['train']={'correct':int(rows_ok(fit['y'],train).sum()),'n':len(train)}
    print(path,correct,flush=True)
    return path,out
def all_checks(workers,only_grid=False):
    require(canonical(npz(W/'model.npz'))==canonical(npz(V/'base_model.npz')),'base')
    ids=read(V/'selected_model_identities.json')
    test=[(f'{k}/n{level}',x) for k,v in ids.items() if k.startswith('bp_') for level,x in v.items()]
    test+=[(k,v) for k,v in ids.items() if not k.startswith('bp_')]
    grid=sorted((T/'payload').glob('bp_*/n*/lr_*/delta.npz'))
    require(len(test)==10 and len(grid)==48,'grid')
    report=read(DIR/"v2.json") if only_grid else {}
    with multiprocessing.Pool(workers) as pool:
        for label,fn,tasks in [('locked',run_test,test),('grid',run_check,grid)]:
            if label=='locked' and only_grid:continue
            report[label]={}
            for key,val in pool.imap(fn,tasks):
                report[label][key]=val
                (DIR/'v2.json').write_text(json.dumps(report,indent=1)+'\n')
            (DIR/'v2.json').write_text(json.dumps(report,indent=1)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,default=1)
    parser.add_argument("--grid",action="store_true")
    opts=parser.parse_args()
    all_checks(opts.workers,opts.grid)
