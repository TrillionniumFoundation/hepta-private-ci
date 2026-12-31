"""Actual module entry/completion hooks; counts never inferred from successful API rows."""
import json
import os
import torch
from qualification_io import identity

class ContextMeter:
    def __init__(self,evidence):
        self.evidence=evidence;self.handles=[];self.rows=0;self.bytes=0
        self.path=evidence.output/'HOOK_ROWS.jsonl'
        self.file=self.path.open('xb')
        self.counts={k:0 for k in ('model_forward_entries','stem_forward_entries',
            'input_projection_entries','input_projection_completed','head_entries','head_completed',
            'block_entries','block_completed','decoder_entries','decoder_completed',
            'completed_block_events','completed_dense_macs','completed_output_tensor_bytes')}
        self.by_kind={k:dict(self.counts) for k in ('image','speech')}

    def add(self,kind,key,amount=1):
        self.counts[key]+=amount;self.by_kind[kind][key]+=amount

    def row(self,kind,site,event,amount=None):
        row=[self.rows,kind,self.evidence.stage,site,event,amount]
        raw=(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n').encode()
        if self.rows>=65536 or self.bytes+len(raw)>8*1024*1024:
            raise RuntimeError('bounded actual hook evidence exhausted')
        self.file.write(raw);self.rows+=1;self.bytes+=len(raw)

    def attach(self,kind,model,head):
        def entry(key,site):
            def hook(module,args):
                self.evidence.check();self.add(kind,key);self.row(kind,site,'enter')
            return hook
        def completed(key,site):
            def hook(module,args,out):
                self.add(kind,key);self.row(kind,site,'complete')
            return hook
        def block_done(module,args,out):
            self.add(kind,'block_completed')
            events=args[0].shape[0]*args[0].shape[1]
            self.add(kind,'completed_block_events',events);self.row(kind,'block','complete',events)
        def linear(name):
            def hook(module,args,out):
                macs=args[0].numel()*module.out_features
                self.add(kind,'completed_dense_macs',macs);self.row(kind,name,'dense_complete',macs)
            return hook
        def decoder_done(module,args,out):
            self.add(kind,'decoder_completed')
            size=out.numel()*out.element_size()
            self.add(kind,'completed_output_tensor_bytes',size);self.row(kind,'decoder','complete',size)
        self.handles += [model.register_forward_pre_hook(entry('model_forward_entries','model')),
            model.stem.register_forward_pre_hook(entry('stem_forward_entries','stem')),
            model.stem.input_projection.register_forward_pre_hook(entry('input_projection_entries','projection')),
            model.stem.input_projection.register_forward_hook(completed('input_projection_completed','projection')),
            head.linear.register_forward_pre_hook(entry('head_entries','head')),
            head.linear.register_forward_hook(completed('head_completed','head')),
            model.decoder.register_forward_pre_hook(entry('decoder_entries','decoder')),
            model.decoder.register_forward_hook(decoder_done)]
        for block in model.stem.blocks:
            self.handles += [block.register_forward_pre_hook(entry('block_entries','block')),
                             block.register_forward_hook(block_done)]
        for name,module in list(model.named_modules())+[('context_head.linear',head.linear)]:
            if isinstance(module,torch.nn.Linear):self.handles.append(module.register_forward_hook(linear(name)))

    def totals(self):return dict(self.counts)
    def flush(self):self.file.flush();os.fsync(self.file.fileno())
    def snapshot(self):
        self.flush()
        return dict(counts=self.totals(),by_kind=self.by_kind,rows=self.rows,
                    raw_rows=dict(path=self.path.name,**identity(self.path)),
                    partial_failed_work='Only observed entries and completed hooks; unobserved work remains unknown.',
                    omitted_from_dense_MAC=['nonlinearities','parameter scans','state copies','hashing','backward','NDU','I/O','Python control'])
    def detach(self):
        for h in self.handles:h.remove()
        self.handles=[]
        self.flush()
