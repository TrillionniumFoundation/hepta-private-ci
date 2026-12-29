"""Check records without a native build. Independently integrate the selected clock."""
from trial_operand import *
from online import Candidates,Source
from operand import register


def independent(rows,side,source,controls,fit):
    m=Model(source)
    baseline=Candidates(controls)
    initial=np.array(source.prior['prior'])
    beta=np.tile(initial,(32,1))
    all_weights=np.array(fit['estimate']['pooled']['weights'])
    fixed=np.array([f['weights'] for f in fit['estimate']['groups']])
    smooth=.95*fixed+.05/7
    b=np.full(7,Q//2,np.int64)
    a=b.copy()
    pole=np.zeros(7)
    loss=[]
    correct=[]
    regimes=[]
    for (_,j,y),x in zip(rows,side,strict=True):
        old=baseline.predict(j)
        ref=beta[j]@old
        p=m.predict(j,x)
        check(np.array_equal(ref,p[0]),'full_online')
        g=m.group
        regimes.append(g)
        s=3.2*(b/Q-.5)+9.6*(a/Q-.5)
        q=np.log(smooth[g])
        read=softmax(q+.5*s)@p
        values=np.vstack([p,all_weights@p,fixed[g]@p,smooth[g]@p,read,read,softmax(q+.5*pole)@p])
        loss.append(-np.log(values[:,y]))
        correct.append(values.argmax(axis=1)==y)
        weighted=beta[j]*old[:,y]**source.prior['eta']
        beta[j]=.95*(weighted/weighted.sum())+.05*initial
        baseline.reveal(y)
        m.reveal(y)
        z=np.log(p[:,y])
        u=np.tanh((z-z.mean())/4)
        b=(24*b+7*a+16)//32+Q//64
        a=(3*a+4)//8+np.floor(5*Q/16*(1+u)).astype(np.int64)
        pole=(43/96)*pole+3*u
    return np.array(loss),np.array(correct),np.asarray(regimes)


def run_checks():
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        code,file=line.split('  ',1)
        check(sha(ROOT/file)==code,'seal '+file)
    check(register()==load(ROOT/'sources.json'),'manifest')
    report=load(ROOT/'report.json')
    audit=load(ROOT/'data/audit.json')
    panel=load(ROOT/'data/events.json')
    check(list(panel)==list(audit)==[r[0] for r in register()['files']],'inventory')
    eligible={name:rows for name,rows in panel.items() if rows}
    check(list(report['files'])==list(eligible) and report['complete']==(len(eligible)==64),'coverage')
    src,records=train_data()
    source=Data(records)
    controls=Source(src[0]|src[1]|src[2])
    fit=load(ROOT/'fit.json')
    peak=np.zeros(len(NAMES)-1)
    values={}
    for name,(rows,x) in zip(eligible,unpack(ROOT/'data/features.npz',eligible),strict=True):
        saved=report['files'][name]
        check(saved['status']==audit[name]['status'] and len(rows)==saved['n']==saved['physical']['writes'],'coverage')
        check(saved['worst']<=np.log(4/3)+1e-12 and saved['interval']<=np.log(2)+1e-9,'budget')
        result=independent(rows,x,source,controls,fit)
        measured=result[0].mean(0)
        errors=abs(measured-np.array([saved['nll'][k] for k in NAMES[:-1]]))
        peak=np.maximum(peak,errors)
        values[name]=result
    check(max(peak)<2e-5,'direct agreement')
    for key,r in report['reports'].items():
        select={'kept':lambda a:a['status']=='kept','excluded':lambda a:a['status']!='kept',
                'strict':lambda a:a['status']=='kept' and a['score']<.60,'all':lambda _:True}[key]
        names=[name for name in eligible if select(audit[name])]
        check(len(names)==r['files'] and sum(len(eligible[name]) for name in names)==r['n'],'sample counts')
        if not names:
            continue
        mat={k:[report['files'][name]['nll'][k] for name in names] for k in NAMES}
        for k,series in mat.items():
            check(abs(np.mean(series)-r['macro'][k])<1e-12,'macro')
        for a,comparisons in r['pairs'].items():
            for b,saved in comparisons.items():
                check(pair(mat[a],mat[b])==saved,'pair')
        slices=r['slices']
        check(slices['accepted']['n']+slices['rejected']['n']==r['n'],'gate accounting')
        check(sum(report['files'][n]['accepted'] for n in names)==slices['accepted']['n'],'gate count')
        if slices['rejected']['n']:
            rejected=slices['rejected']['micro']
            check(rejected['guarded']==rejected['full_online'],'fallback')
        index=np.concatenate([values[n][2] for n in names])
        for i,tag in enumerate(('same','local','source','novel')):
            check(slices[tag]['n']==int((index==i).sum()),'route')
    return dict(files=len(eligible),peak_file_error=dict(zip(NAMES[:-1],peak.tolist())))


if __name__=='__main__':
    print(run_checks())

