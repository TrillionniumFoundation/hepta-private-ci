"""Measure wall time from process launch to held predictions, with a frozen development stopping rule."""
import argparse
from pathlib import Path
import sys
import json
import time
from subprocess import run


def campaign(data,out):
    out.mkdir(parents=True,exist_ok=False)
    records=[]
    for seed in (71,137,263):
        order=('bp','direct') if seed==137 else ('direct','bp')
        for family in order:
            start=time.monotonic()
            run([sys.executable,__file__,'worker','--seed',str(seed),'--family',family,
                 '--data',str(data),'--out',str(out)],check=True)
            cold=time.monotonic()-start
            item=json.loads((out/f'{seed}_{family}'/'metrics.json').read_text())
            records.append({**item,'cold_seconds':cold})
            print(seed,family,round(cold,3),item['stopping_step'],flush=True)
    (out/'cold.json').write_text(json.dumps(records,indent=2)+'\n')


def worker(args):
    from native_compare import EncoderAndHead, evaluate, setup, split, study, torch, np,F
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(args.seed)
    x,y,held,target,_=study.read_inputs(args.data)
    ids,dev=split(args.seed,x,y)
    net=setup(args.family,args.seed,x,y,ids)
    direct=args.family=='direct'
    opt=None if direct else torch.optim.Adam(net.parameters(),lr=.003)
    out=args.out/f'{args.seed}_{args.family}'
    out.mkdir(exist_ok=False)
    gates=[]
    for step in range(1 if direct else 193):
        if step in (0,12,48,96,192):
            _,m=evaluate(net,x[dev],y[dev]);gates.append({'step':step,**m})
            if m['accuracy']>=.90 and m['nll']<=1.75:
                break
        if not direct and step<192:
            ix=ids[step%48]
            opt.zero_grad(set_to_none=True);F.cross_entropy(net(x[ix]),y[ix]).backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1,error_if_nonfinite=True);opt.step()
    torch.save(net.state_dict(),out/'candidate.pt')
    restored=EncoderAndHead();restored.load_state_dict(torch.load(out/'candidate.pt',weights_only=True))
    logits,report=evaluate(restored,held,target)
    np.savez_compressed(out/'held.npz',logits=logits.numpy(),label=target.numpy())
    result={'seed':args.seed,'family':args.family,'stopping_step':step,'development':gates,'held':report,
            'joint_gate':bool(gates[-1]['accuracy']>=.90 and gates[-1]['nll']<=1.75 and report['accuracy']>=.90 and report['nll']<=1.75)}
    (out/'metrics.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('op',choices=['campaign','worker'])
    p.add_argument('--out',required=True,type=Path);p.add_argument('--data',required=True,type=Path)
    p.add_argument('--seed',type=int);p.add_argument('--family')
    args=p.parse_args()
    if args.op=='campaign':campaign(args.data,args.out)
    else:worker(args)
