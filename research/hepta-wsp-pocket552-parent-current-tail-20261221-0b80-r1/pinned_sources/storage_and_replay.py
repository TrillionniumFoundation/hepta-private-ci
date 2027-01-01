"""Original-class F32 readout replay, original norm, and original ACT tail AST.

All routines are inert at import.  Caller must provide frozen source/context,
the actual six-tensor artifact and full ACT0 base words. No encoder is created.
"""
import ast
import copy
import hashlib
import types


def canonical_row_artifact(original_adapter, frozen_base_row, ideal_row):
    import numpy as np
    if len(frozen_base_row)!=768*4 or original_adapter.tensors['model.scorer.3.A'].shape!=(1,768) or original_adapter.tensors['model.scorer.3.B'].shape!=(1,1):
        raise ValueError('ORIGINAL_SCORER3_FACTOR_SHAPE')
    base=np.frombuffer(frozen_base_row,dtype='<f4').astype(np.float64)
    row=np.asarray(ideal_row,dtype=np.float64).reshape(768)
    A=np.asarray(row-base,dtype='<f4').reshape(1,768)
    if not np.isfinite(A).all(): raise ValueError('NONFINITE_STORAGE')
    replacements={'model.scorer.3.A':A.tobytes(),'model.scorer.3.B':np.array([[1.]],dtype='<f4').tobytes()}
    data=bytearray(original_adapter.raw)
    for name,raw in replacements.items():
        t=original_adapter.tensors[name]
        if len(raw)!=len(t.raw): raise ValueError('FACTOR_EXTENT')
        data[t.start:t.end]=raw
    new=type(original_adapter).parse(bytes(data))
    original_adapter.changes(new,set(replacements))
    return new


def restore_all_factors(context,adapter):
    import torch
    with torch.no_grad():
        for path,wrapper in context['adapters'].items():
            for factor in ('A','B'):
                t=adapter.tensors['model.'+path+'.'+factor]
                getattr(wrapper,factor).copy_(context['tensor'](t.raw,t.shape))


def effective_and_original_norm(context,adapter):
    import torch
    restore_all_factors(context,adapter)
    with torch.no_grad():
        words={name:raw_f32(w.full_effective_weight()) for name,w in context['adapters'].items()}
        receiver=types.SimpleNamespace(adapters=context['adapters'],parent_effective=context['parents'])
        norm=context['modules']['model'].TradingDecisionCell.norm_report(receiver)
    if set(norm['layers'])!={'scorer.1','scorer.3','act_head.2'}:raise ValueError('INCOMPLETE_ORIGINAL_NORM')
    return words,norm


def raw_f32(t):
    import torch
    if t.dtype!=torch.float32:raise ValueError('F32_REQUIRED')
    return t.detach().cpu().contiguous().numpy().astype('<f4',copy=False).tobytes()


def price_row_replay(context,hidden_raw):
    import torch
    if len(hidden_raw)!=7*768*4:raise ValueError('ROW_SHAPE')
    x=context['tensor'](hidden_raw,(1,7,768));w=context['adapters']['scorer.3']
    with torch.no_grad():
        unmerged=w(x).squeeze(-1).float()
        merged=torch.nn.functional.linear(x,w.full_effective_weight(),w.base.bias).squeeze(-1).float()
    return {'unmerged':raw_f32(unmerged),'merged':raw_f32(merged)}


def compile_original_act_tail(common_raw,common_sha256):
    """Compile unchanged tail statements from pinned original DecisionModel.forward.

    Starts at p=softmax(logits.detach()). Pooled input comes from the exact saved
    act_input[:768]. This is an original-tail AST replay, not whole-model replay.
    """
    import torch
    if hashlib.sha256(common_raw).hexdigest()!=common_sha256:raise ValueError('COMMON_SOURCE_PIN')
    tree=ast.parse(common_raw)
    helper=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='_autocast_enabled')
    cls=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='DecisionModel')
    forward=next(x for x in cls.body if isinstance(x,ast.FunctionDef) and x.name=='forward')
    indices=[i for i,n in enumerate(forward.body) if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='p']
    if len(indices)!=1:raise ValueError('ACT_TAIL_START_UNIQUE')
    body=copy.deepcopy(forward.body[indices[0]:])
    if not isinstance(body[-1],ast.Return):raise ValueError('ACT_TAIL_RETURN')
    fn=ast.parse('def _tail(self, logits, marker_mask, h):\n    pass\n').body[0]
    fn.body=body
    module=ast.fix_missing_locations(ast.Module(body=[copy.deepcopy(helper),fn],type_ignores=[]))
    ns={'torch':torch};exec(compile(module,'<pinned_original_ACT_tail>','exec'),ns)
    return ns['_tail'],hashlib.sha256(ast.dump(ast.Module(body=body,type_ignores=[]),include_attributes=False).encode()).hexdigest()


def bind_act_receiver(context,act0_weight_raw,act0_bias_raw):
    import torch
    if len(act0_weight_raw)!=256*772*4 or len(act0_bias_raw)!=256*4:
        raise ValueError('FULL_ACT0_F32_WORDS_REQUIRED')
    class SavedAffine(torch.nn.Module):
        # Reuse the installed original Linear.forward; no random initializer.
        forward=torch.nn.Linear.forward
        def __init__(self):
            super().__init__()
            self.register_buffer('weight',context['tensor'](act0_weight_raw,(256,772)))
            self.register_buffer('bias',context['tensor'](act0_bias_raw,(256,)))
    return types.SimpleNamespace(act_head=torch.nn.Sequential(SavedAffine(),torch.nn.GELU(approximate='none'),context['adapters']['act_head.2']).eval())


def replay_act_tail(context,tail,receiver,original_act_input_raw,price_raw):
    import torch
    logits=context['tensor'](price_raw,(1,7))
    pooled=context['tensor'](original_act_input_raw,(1,772))[:,:768].reshape(1,1,768)
    mask=torch.ones((1,7),dtype=torch.bool)
    with torch.no_grad():
        _,actions=tail(receiver,logits,mask,pooled)
        decisions=context['modules']['resident_action_v2_research'].v2_action_inference(actions,context['profile'])
    return {'action_logits':raw_f32(actions),'decisions':decisions}
