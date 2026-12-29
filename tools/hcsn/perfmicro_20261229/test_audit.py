"""Generate non-host clocks to cross-check the numeric replay decoder."""
from copy import deepcopy
from pathlib import Path
import json,sys
import audit,replay,compose

def check(installer):
    _,bundle=compose.extract(installer.read_text())
    rt={}
    exec(compile(compose.dec(bundle['extra']['protocol/nanos.py'][1]),'nanos.py','exec'),rt)
    names=rt['timeline'](audit.STAGES)
    assert [k for _,k in names]==audit.DETAIL
    data=dict(mode='local',qualification=False,pin='b'*64,trial=replay.TRIAL,driver=replay.DRIVER,
              protocol=replay.PROTOCOL,build={'profile':replay.PROFILE},rows=[])
    for i,arm in enumerate(replay.ORDER):
        nonce=f'{i+1:064x}'
        lanes=2 if i<2 else 16
        spans=[]
        logs=[]
        phases={tag:[[]] for tag in ('B','B2','C')}
        for lane in range(lanes):
            spans.append([])
            lines=['EXECUTOR '+{'R':'two','T':'current'}[arm]]
            clock=0
            for j,(tag,k) in enumerate(names):
                span=10+(i+5*j+lane)%31
                spans[-1].append(span)
                clock+=span
                if tag=='CPUPOINT':lines.append(f'ACCOUNT {k} 0 0 0 0')
                lines.append(f'{tag} {k} {clock}')
                if k in phases:phases[k][0].append(clock+1)
            logs.append(('\n'.join(lines)+'\n').encode())
        metrics=dict.fromkeys(replay.NUMBERS,1)
        metrics.update(lanes=lanes,window_ns=2,total_ns=3,actor_us=2,collected_lane_us=1000)
        metrics.update({'live_'+k+'_ns':sum(v[0]) for k,v in phases.items()})
        result=rt['summarize'](arm,logs,audit.STAGES,dict(phases=phases),metrics['collected_lane_us'],nonce)
        data['rows'].append(dict(slot=i,arm=arm,live_ns=[p[0] for p in phases.values()],
            lane_segments_ns=spans,runtime_sha=replay.sha(replay.wire(result)),replay_sha='e'*64,
            template_sha=result['template_id'],mutations=23,costs=metrics))
    accepted=audit.summarize(replay.unpack(replay.compress(data).encode()))
    assert accepted['complete'] and len(accepted['T_minus_R'])==4
    count=0
    for test in range(10):
        for field,bad in [('live_ns',[[1],[2],[3]]),('runtime_sha','0'*64),('arm','X'),('mutations',22),
                          ('lane_segments_ns',[[0]]),('slot',12),('template_sha',data['rows'][test-1]['template_sha'])]:
            obj=deepcopy(data)
            obj['rows'][test][field]=bad
            try:audit.summarize(obj)
            except ValueError:count+=1
            else:raise AssertionError(field)
    return dict(accepted_synthetic_batches=10,rejected_changes=count,
                lanes=sum(r['costs']['lanes'] for r in data['rows']),agentd_run=False,qualification=False)
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(check(Path(sys.argv[1])),indent=2,sort_keys=True))
