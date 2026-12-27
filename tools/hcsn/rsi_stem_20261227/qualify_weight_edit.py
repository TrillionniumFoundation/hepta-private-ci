"""Small real-text development qualification; never a foundation-model claim."""
from __future__ import annotations
import argparse
import dataclasses
import json
import time
from pathlib import Path
import torch
from config import HCSNConfig
from model import HCSNLanguageModel, HCSNStem
from weight_edit_train import EditConfig, HeadTarget, WeightSpaceTrainer, evaluate_batches


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',default='/workspace/scratch/131612d1dcfb/char/data/tinyshakespeare/input.txt')
    parser.add_argument('--output',default='/tmp/hcsn_stem49878/scale_design/weight_edit_qualification.json')
    parser.add_argument('--steps',type=int,default=64)
    parser.add_argument('--width',type=int,default=32)
    args=parser.parse_args()
    torch.set_num_threads(2)
    torch.set_grad_enabled(False)
    torch.manual_seed(49878)
    raw=Path(args.source).read_bytes()
    # History-exposed development text. Adjacent ranges are sample-disjoint,
    # but cannot be called previously unseen scientific confirmation data.
    train=torch.tensor(list(raw[:65536]),dtype=torch.long)
    validation=torch.tensor(list(raw[80000:96384]),dtype=torch.long)
    batch=4; length=32
    def batches(data,n=8):
        for k in range(n):
            start=k*batch*length
            chunk=data[start:start+batch*length+1]
            yield chunk[:-1].reshape(batch,length),chunk[1:].reshape(batch,length)
    config=HCSNConfig(width=args.width,layers=2,vocab_size=256,scan_mode='parallel')
    model=HCSNLanguageModel(config)
    initial={k:v.detach().clone() for k,v in model.state_dict().items()}
    edit=EditConfig(column_block=args.width,blocks_per_step=2,fit_tokens=128,
                    head_target_step=.5,body_target_step=.08,input_target_step=.01,
                    max_relative_weight_update=.15,max_backtracks=4,scan_mode='parallel')
    trainer=WeightSpaceTrainer(model,edit)
    before=evaluate_batches(model,batches(validation),scan_mode='parallel')
    metrics=[]; started=time.perf_counter()
    for i in range(args.steps):
        start=(i*batch*length)%(len(train)-batch*length-1)
        chunk=train[start:start+batch*length+1]
        metrics.append(trainer.step(chunk[:-1].reshape(batch,length),chunk[1:].reshape(batch,length)))
    duration=time.perf_counter()-started
    after=evaluate_batches(model,batches(validation),scan_mode='parallel')
    changes={name:{'nonzero_changed':int(torch.count_nonzero(p.float()-initial[name].float())),
                   'elements':p.numel(),'delta_norm':float((p.float()-initial[name].float()).norm())}
             for name,p in model.state_dict().items()}
    # A deliberately impossible acceptance threshold must restore every weight.
    saved={k:v.clone() for k,v in model.state_dict().items()}
    rejecting=WeightSpaceTrainer(model,dataclasses.replace(edit,min_improvement=1e10,max_backtracks=1))
    x,y=next(batches(train,1)); rejected=rejecting.step(x,y)
    rollback_exact=all(torch.equal(saved[k],v) for k,v in model.state_dict().items())
    if rejected['accepted'] or not rollback_exact:
        raise AssertionError('rejection did not restore exact weights')
    # Multi-head event API uses measurable future bytes and bit values only.
    # It is an interface qualification, not fabricated RSI action/belief labels.
    event_config=HCSNConfig(width=16,layers=2,input_dim=8,
        heads={'future_byte':{'kind':'ce','dim':256},'future_bits':{'kind':'mse','dim':8}},scan_mode='parallel')
    event=HCSNStem(event_config)
    event_edit=WeightSpaceTrainer(event,dataclasses.replace(edit,column_block=16))
    bits=((x.unsqueeze(-1)>>torch.arange(8))&1).float()
    future=((y.unsqueeze(-1)>>torch.arange(8))&1).float()
    mask=torch.ones_like(y,dtype=torch.bool); mask[:,0]=False
    future[:,0]=float('nan')
    event_result=event_edit.step(bits,{
      'future_byte':HeadTarget(y,kind='ce',mask=mask,weight=1.,provenance='actual_next_byte_from_development_text'),
      'future_bits':HeadTarget(future,kind='mse',mask=mask,weight=.1,provenance='bits_of_actual_next_byte')})
    output={'source':args.source,'source_bytes':len(raw),'exposure':'historically used development source; no unseen/foundation claim',
        'source_ranges':{'train':[0,65536],'validation':[80000,96384]},
        'model':dataclasses.asdict(config),'parameters':sum(p.numel() for p in model.parameters()),
        'edit':dataclasses.asdict(edit),'steps':args.steps,'accepted_steps':sum(m['accepted'] for m in metrics),
        'elapsed_seconds':duration,'training_prediction_tokens':args.steps*batch*length,
        'validation_before':before,'validation_after':after,'parameter_changes':changes,
        'all_body_tensors_changed':all(v['nonzero_changed']>0 for k,v in changes.items() if k.startswith('blocks.')),
        'all_parameter_tensors_changed':all(v['nonzero_changed']>0 for v in changes.values()),
        'no_parameter_gradients':all(p.grad is None for p in model.parameters()),
        'autograd_disabled':not torch.is_grad_enabled(),'rollback_exact':rollback_exact,
        'multhead_event_qualification':event_result,'trainer_state':trainer.state_dict(),'steps_detail':metrics}
    Path(args.output).write_text(json.dumps(output,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print(json.dumps({k:output[k] for k in ('parameters','steps','accepted_steps','elapsed_seconds','validation_before','validation_after','all_body_tensors_changed','all_parameter_tensors_changed','rollback_exact','autograd_disabled')},indent=2))


if __name__=='__main__':
    main()
