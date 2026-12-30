"""Portable result checks, plus opt-in isolated GUI replay."""
import argparse,json,platform,sys
import protocol as P
from observer import inspect

ROOT=P.ROOT
need=P.require
FILES=('App.java','screen.py','protocol.py','observer.py','check.py','PROTOCOL_ZH.md')


def lock():
    return P.envelope(scope='same-input-transfer',parent=P.PINS,external_actions=0,
                      files={p:P.h((ROOT/p).read_bytes()) for p in FILES})


def check(data):
    need(data==P.envelope(sessions=data['sessions'],external_actions=0))
    checks=0
    for session,(record,plan) in enumerate(zip(data['sessions'],P.plans(),strict=True),1):
        outcomes=[]
        raw=b''
        states=[P.digest(inspect(raw,session))]
        for i,item in enumerate(plan,1):
            raw+=item['receipt'].encode('ascii')+b'\n'
            view=inspect(raw,session)
            need(view==item['view'])
            states.append(P.digest(view))
            outcomes.append(dict(step=i,outcome=item['outcome'],ledger=view['sha256'],
                                 status='readback' if i==1 else 'ack',after=P.digest(view['rows'])))
        controls=dict(truncated=1,foreign=1,revision=1,target=1,action=1,jump=1,replay=12,
                      not_committed=1,commit_no_ack=1,live_drift=1,restart_drift=1,incorrect_top=1)
        sequence=[0]*9+[1]*3+[2]*2+[3]*2+[-1]+[3]*3+[n for n in range(4,13) for _ in (0,1)]+[12]*2
        trace=[states[n] if n>=0 else P.digest({'invalid':True}) for n in sequence]
        need(record==dict(session=session,events=outcomes,controls=controls,checks=len(trace),
                          check_chain=P.digest(trace)))
        checks+=len(trace)
    return P.envelope(external_actions=0,reference='neuron_task',observations=32,prior_abstentions=96,
                      new_native_ticks=0,java_drafts=20,cleanup=4,checks=checks,
                      recovered_ack_loss=2,retried_precommit=2,rejected_old_frames=24,
                      risk_before_handoff=P.risk(),source=P.PINS['NATIVE'])


def seal(name,data,write):
    raw=P.canonical(data)+b'\n'
    path=ROOT/(name+'.json')
    if write and not path.exists():
        with path.open('xb') as f:
            f.write(raw)
    need(path.read_bytes()==raw)
    print(name,P.h(raw),len(raw),flush=True)
    return P.h(raw)


def verify(data,write=False):
    digest=seal('LOCK',lock(),write)
    result=check(data)
    gui=seal('BOARD',dict(data,stamp=digest),write)
    seal('RESULTS',dict(result,stamp=digest,board=gui),write)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--gui',action='store_true')
    mode.add_argument('--pipe',action='store_true')
    args=parser.parse_args()
    seal('LOCK',lock(),False)
    if args.gui or args.pipe:
        import screen
        print('execution platform',platform.system(),platform.machine(),flush=True)
        receipt=screen.launch(pipe=args.pipe)
    else:
        receipt=json.loads((ROOT/'BOARD.json').read_bytes())
        receipt.pop('stamp')
    verify(receipt)
