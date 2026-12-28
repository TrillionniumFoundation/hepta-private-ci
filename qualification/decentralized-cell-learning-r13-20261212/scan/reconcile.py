"""Check provenance, historic v1 arrays, v2 lossless archive and selection."""
from common import *
from recheck import FILES,group
import tarfile,collections

PINS={
    'scan/archives/BP_ORIGINAL_JSON_v2.tar.xz':'48c75eb5243ed32317fc0502e0e7d7ea5841056d48c4947779c1c7da892ec9d8',
    'scan/archives/BP_PREDICTIONS.zip':'3963d3b5646c30c737d219d313172496ad30f4d71986cfe77e5fc1648f5ed27e',
    'scan/archives/BP_SEALED_INPUT.zip':'94c158d6199c2bff77e4fe9846d428eef4d2b7ea8a58ad578c46cf90ee84b51d',
    'scanraw/scan_grammar_bp_v2_evidence.tar.gz':'dd0e3f89c5281d2290ceac7f251409e3b54efa3fe8abdd0f1299bec26455ef01',
    'scanraw/scan_grammar_bp_v2_training_supplement.tar.gz':'b3899ce100191816cbafae39766dd2f779bb4e26fa55489c7c29ff413b3f025d',
}
def metrics(y,base,v,expected=None):
    left=rows_ok(y,base)
    right=rows_ok(y,v)
    correct=int(right.sum())
    fixed=int((~left&right).sum())
    broken=int((left&~right).sum())
    m={'correct':correct,'n':len(y),'fixed':fixed,'broken':broken}
    if expected is not None:
        for k in ['n','fixed','broken']:
            if len(y) or k=='n':require(m[k]==expected[k],(k,expected))
        if len(y):
            mask=y!=-1
            for k,z in [('base',base),('child',v)]:
                require(rows_ok(y,z).mean()==expected['em_'+k],'em_'+k)
                require((y[mask]==z[mask]).mean()==expected['token_acc_'+k],'token_'+k)
    return m

def v1():
    data,hs=split()
    bm,cm=models()
    t=tarfile.open(ARCH/'BP_ORIGINAL_JSON_v2.tar.xz')
    def get(path):return json.load(t.extractfile(path))
    protocol=get('implementation/PROTOCOL.json')
    require(hs==protocol['sealed_content_sha256'],'sealed')
    require(canonical(bm)==protocol['parent_params_sha256'],'parent')
    require(digest(W/'forward.py')==protocol['forward_sha256'],'ref')
    s=get('sealed_readout/SEALED_READOUT_RESULT.json')
    base=npz(scratch()/'parent.npz')
    edit=npz(scratch()/'replay.npz')
    report={'split':hs,'parent':canonical(bm),'edited':canonical(cm),'parent_predictions':canonical(base),
            'edited_predictions':canonical(edit),'parent_to_edit':{},'selections':{}}
    arrays={}
    with zipfile.ZipFile(ARCH/'BP_PREDICTIONS.zip') as z:
        for r in s['model_readouts']:
            m=r['child_sha256']
            blob=z.read(m+'/PREDICTIONS.npz')
            require(sha256(blob).hexdigest()==r['predictions_sha256'],'bp file')
            arrays[m]=p=npz(io.BytesIO(blob))
            require(canonical(p)==r['prediction_content_sha256'],'bp content')
    require(canonical(arrays[canonical(bm)])==canonical(base),'v1 parent')
    ids=read(V/'selected_model_identities.json')
    require(canonical(cm)==ids['published_edit']['canonical_sha256'],'published weight')
    test=group('test_data.npz')
    for k in PART:
        for field in 'xy':
            require(np.array_equal(test[k][field],data[k][field]),k+field)
        require(np.array_equal(edit[k],np.load(V/f'published_edit_test_{k}_prediction.npy',allow_pickle=False)),'published prediction')
        report['parent_to_edit'][k]=metrics(data[k]['y'],base[k],edit[k])
    require([report['parent_to_edit'][k]['correct'] for k in PART]==[2563,996],'edit quality')
    for name,r in s['methods'].items():
        fit=get('fits/'+name+'/SELECTION.json')['fit_record']
        fit_ids=fit['fit_ids']
        for kind,v in r['selections'].items():
            m=v['choice']['child_sha256']
            p=arrays[m]
            rec={'model':m,'predictions':canonical(p),'fresh_forward':m==canonical(bm)}
            for k in PART:
                y=data[k]['y']
                fitted=np.isin(data[k]['idx'],fit_ids)
                require(sorted(data[k]['idx'][fitted].tolist())==sorted(fit['overlap_ids']['sealed_'+k]),'fit ids')
                a=metrics(y,base[k],p[k],v['readout'][k])
                for subset,mask in [('in_fit',fitted),('not_in_fit',~fitted)]:
                    ref=v['readout']['fit_coverage'][k][subset]
                    a[subset]=metrics(y[mask],base[k][mask],p[k][mask],ref)
                    a[subset]['bp_to_edited']=metrics(y[mask],p[k][mask],edit[k][mask])
                rec[k]=a
            report['selections'][name+'/'+kind]=rec
    require(len(report['selections'])==6,'arms')
    t.close()
    return report

def v2():
    plan=read(T/'MANIFEST.json')
    base=npz(V/'base_model.npz')
    require(canonical(base)==canonical(npz(W/'model.npz')),'v2 parent')
    counts=collections.Counter()
    n=0
    for r in plan['entries']:
        rel=r['path']
        counts[r['mode']]+=1
        if rel in FILES:blob=FILES[rel].read_bytes()
        else:
            p=restore(base,npz(FILES[r['delta_path']]))
            require(set(p)==set(r['keys']),'keys')
            buf=io.BytesIO()
            np.savez(buf,**{k:p[k] for k in r['keys']})
            blob=buf.getvalue()
        require(len(blob)==r['bytes'] and sha256(blob).hexdigest()==r['sha256'],rel)
        n+=len(blob)
    require(sum(counts.values())==plan['original_file_count']==334 and n==plan['original_bytes'],'v2 aggregate')
    info={'modes':dict(counts),'nbytes':n,'archive_files':{}}
    for d in [T,V]:
        with tarfile.open(ROOT/'scanraw'/(d.name+'.tar.gz')) as z:
            num=0
            for f in z:
                if not f.isfile():continue
                rel=Path(f.name)
                if rel.parts[0]==d.name:rel=Path(*rel.parts[1:])
                require(not rel.is_absolute() and '..' not in rel.parts,'path')
                file=d/rel
                require(file.is_file() and digest(file)==sha256(z.extractfile(f).read()).hexdigest(),f.name)
                num+=1
            info['archive_files'][d.name]=num
    return info

def selected():
    observed=read(DIR/'v2.json')
    require(len(observed['grid'])==48 and len(observed['locked'])==10,'complete')
    d=group('checks.npz')
    base=npz(W/'model.npz')
    parent=pred(reference(),base,d)
    result={}
    for key,r in observed['locked'].items():
        if not key.startswith('bp_'):continue
        evidence=read(E/key/'selection_before_test.json')
        eligible=[]
        for c in evidence['candidates']:
            sub=key+'/'+c['candidate']
            p={k:np.load(FILES[sub+f'/check_{k}_prediction.npy'],allow_pickle=False) for k in PART}
            require(canonical(p)==observed['grid'][sub]['predictions'],'fresh check')
            require(c['params_sha256']==observed['grid'][sub]['model'],'fresh child')
            m={k:metrics(d[k]['y'],parent[k],p[k],c[k]) for k in PART}
            delta=[m[k]['fixed']-m[k]['broken'] for k in PART]
            change=npz(FILES[sub+'/delta.npz'])
            norm=np.sqrt(sum(float((v.astype(float)**2).sum()) for v in change.values()))
            require(abs(norm-c['l2_delta'])<1e-6,'norm')
            if delta[1]>=-5:eligible.append(((delta[0],delta[1],-norm),c['candidate'],c['params_sha256'],p))
        _,name,identity,p=max(eligible,key=lambda q:q[0]) if eligible else (None,'unchanged',canonical(base),parent)
        require(name==evidence['selection']['name'] and identity==r['model'],key)
        for k in PART:
            q=E/key/f'selected_check_{k}_prediction.npy'
            if q.is_file():
                require(np.array_equal(p[k],np.load(q,allow_pickle=False)),key)
            else:
                require(name=='unchanged' and np.array_equal(p[k],parent[k]),key)
            require(rows_ok(d[k]['y'],p[k]).mean()==evidence['selection'][k+'_check_em'],key)
        result[key]={'name':name,'eligible':len(eligible),'model':identity}
    require(len(result)==8,'v2 decisions')
    return result

if __name__=='__main__':
    for path,h in PINS.items():require(digest(ROOT/path)==h,path)
    report={'sources':PINS,'v1':v1(),'v2':v2()}
    if '--preflight' not in sys.argv:report['v2']['selections']=selected()
    if '--preflight' in sys.argv:print(report['v2'])
    else:
        (DIR/'audit.json').write_text(json.dumps(report,indent=1)+'\n')
        print('all checks passed')
