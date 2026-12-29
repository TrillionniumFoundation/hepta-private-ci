"""Verify path order, edits and paired claims without native code or raw programs."""
from final_trial import HERE,verify,register,load,NAMES,IDX,pair,np,check,sha


def validate():
    verify()
    report=load(HERE/'report.json')
    rows=load(HERE/'data/events.json')
    audit=load(HERE/'data/audit.json')
    check(list(rows)==list(audit)==[r[0] for r in register()['files']],'manifest')
    check(report['seal']==sha(HERE/'FREEZE.sha256'),'seal')
    valid={name:l for name,l in rows.items() if l}
    check(list(valid)==list(report['files']) and len(valid)==147 and report['complete'],'completeness')
    previous=report['initial']
    total=0
    bins={key:[] for key in ('all','kept','excluded','strict','first73','last74')}
    for ix,(name,record) in enumerate(report['files'].items()):
        receipt=record['editor']
        check(receipt['n']==record['n']==len(rows[name]),'file size')
        check(receipt['previous']==44827+total and record['previous_labels']==57061+total,'label clock')
        check(previous==receipt['before'] and receipt['after']!=previous,'head transitions')
        check(max(receipt[k] for k in ('peak','error','silent','protected','log_gap'))<2e-4,'numerical')
        check(abs(record['nll']['edited']-record['nll']['formula'])<=receipt['log_gap']+1e-12,'direct')
        check(record['gate']['max_excess']<=np.log(4/3)+1e-12 and
              record['gate']['interval']<=np.log(2)+1e-9,'risk')
        total+=record['n']
        previous=receipt['after']
        entry=audit[name]
        check(entry['status']==record['status'],'selection')
        if record['n']>=8:
            check((entry['score']<.80)==(entry['status']=='kept'),'dedup')
        bins['all'].append(record)
        bins['first73' if ix<73 else 'last74'].append(record)
        bins['kept' if entry['status']=='kept' else 'excluded'].append(record)
        if entry['status']=='kept' and entry['score']<.60:
            bins['strict'].append(record)
    for group,records in bins.items():
        stats=report['sections'][group]
        check(stats['files']==len(records) and stats['n']==sum(r['n'] for r in records),'inventory')
        if not records:
            continue
        series={k:np.array([r['nll'][k] for r in records]) for k in NAMES}
        for k,val in series.items():
            check(abs(val.mean()-stats['macro'][k])<1e-12,'macro')
            check(abs(np.average(val,weights=[r['n'] for r in records])-stats['slices']['all']['nll'][k])<1e-11,
                  'micro')
            check(sum(r['correct'][k] for r in records)==stats['slices']['all']['correct'][k],'accuracy')
        for a,vs in stats['pairs'].items():
            for b,saved in vs.items():
                check(pair(series[a],series[b])==saved,'pair')
        accepted=sum(r['gate']['accepted'] for r in records)
        rejected=stats['slices']['rejected']
        check(stats['slices']['accepted']['n']==accepted and rejected['n']+accepted==stats['n'],'gate counts')
        check(not rejected['n'] or rejected['nll']['guarded']==rejected['nll']['count_dual'],'fallback')
    print('verified files, targets and final physical head',len(valid),total,previous)


if __name__=='__main__':
    validate()

