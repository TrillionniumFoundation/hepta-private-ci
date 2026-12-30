"""Consume the exact cold-read ratios via the frozen HIA Cores V9 scalar graph."""
import json, sys
from pathlib import Path
import predictor_native as native

def consume(root,path,result):
    p,vm,_=native.get(root,path)
    rows=[]
    for sweep in result['writes']:
        counts=[]
        for j,(numerator,total) in enumerate(sweep['ratios']):
            counts.extend([numerator-native.S[j],total-numerator-(12-native.S[j])])
        native.check(min(counts)>=0 and max(counts)<=65536,'readout')
        raw=native.pack(counts)
        received=[]
        for c in range(8):
            args=[c>>2,(c>>1)&1,c&1,0,0,*raw]
            y=vm.execute_program(p,'step',args,max_steps=1379)
            expected=native.proposal(c,0,0,counts)[1]
            native.check(y['status']=='returned' and y['program_sha256']==native.PROGRAM and
                         y['steps']==1379 and y['word_bits']==64 and y['values']==expected,'HIA step')
            received.append(y['values'][:9])
        rows.append(dict(name=sweep['name'],digest=sweep['raw'],responses=received))
    native.check(rows[0]['responses']==rows[2]['responses'] and
                 rows[1]['responses']==rows[3]['responses'] and
                 rows[0]['responses']!=rows[1]['responses'],'compare')
    return dict(calls=32,steps=32*1379,graph=native.PROGRAM,reads=rows,
                live_user_data=False,closed_writes=0,device_actions=0)

if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    r=json.loads(Path(__file__).with_name('late_pred.json').read_text())
    print(json.dumps(consume(root,Path(sys.argv[2]),r),sort_keys=True))
