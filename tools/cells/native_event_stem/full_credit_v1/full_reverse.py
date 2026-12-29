"""Reverse both residual/recurrent layers and the input projection in native HIA."""
from full_contract import *


def emit_reverse(a):
    base=[('p','readbuf'),('w','mutbuf')]+[(k,'i64') for k in ('t','layer','param','trace','state')]
    v=a.function('full_reverse_layer',base,result='u32')
    a.branch(a.cmp('eq',v['layer'],a.c(0)),'input_embedding',[v[k] for k,_ in base],
             'previous_layer',[v[k] for k,_ in base])
    v=a.block('input_embedding',base)
    xp=a.add(a.c(EVENT_START+1),a.mul(v['t'],a.c(ROW_WORDS)))
    a.call('matvec',v['p'],v['w'],a.c(PARAM_START),xp,a.c(LAYER_INPUT),a.c(D),a.c(INPUT),a.c(1),typ=None)
    a.jump('out_seed',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('previous_layer',base)
    xp=a.sub(v['trace'],a.c(D*len(STATIONS)-19*D))
    a.call('copy_work',v['w'],xp,a.c(LAYER_INPUT),a.c(D),typ=None)
    a.jump('out_seed',[v[k] for k,_ in base]+[a.c(0)])
    fields=base+[('i','i64')];v=a.block('out_seed',fields)
    value=a.qm(a.c(quantize(2**-.5)),a.load(v['w'],a.add(a.c(DY),v['i'])))
    a.store(v['w'],a.add(a.c(OUT_ADJOINT),v['i']),value);v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(D)),'out_seed',[v[k] for k,_ in fields],
             'out_projection',[v[k] for k,_ in base])
    v=a.block('out_projection',base)
    a.call('full_zero',v['w'],a.c(MIX_ADJOINT),a.c(D),typ=None)
    status=a.call('full_affine_backward',v['p'],v['w'],a.add(v['param'],a.c(3*(D*D+D))),
        a.add(v['trace'],a.c(17*D)),a.c(OUT_ADJOINT),a.c(MIX_ADJOINT),a.c(D),a.c(D),a.c(0),typ='u32')
    a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'scalar',[v[k] for k,_ in base]+[a.c(0)],'invalid',[])
    v=a.block('scalar',fields)
    reset=a.load(v['p'],a.add(a.c(EVENT_START),a.mul(v['t'],a.c(ROW_WORDS))))
    a.branch(a.cmp('eq',reset,a.c(1)),'previous_ready',[v[k] for k,_ in fields]+[a.c(Q//2),a.c(Q//2),reset],
             'choose_previous',[v[k] for k,_ in fields]+[reset])
    prev=fields+[('reset','i64')];v=a.block('choose_previous',prev)
    a.branch(a.cmp('eq',v['t'],a.c(0)),'initial',[v[k] for k,_ in prev],'past_event',[v[k] for k,_ in prev])
    v=a.block('initial',prev)
    at=a.add(a.c(STATE_START),a.add(a.mul(v['layer'],a.c(2*D)),v['i']))
    bp=a.load(v['p'],at);rp=a.load(v['p'],a.add(at,a.c(D)))
    a.jump('previous_ready',[v[k] for k,_ in fields]+[bp,rp,v['reset']])
    v=a.block('past_event',prev)
    at=a.add(a.sub(v['trace'],a.c(TRACE_WORDS)),v['i'])
    bp=a.load(v['w'],a.add(at,a.c(13*D)));rp=a.load(v['w'],a.add(at,a.c(14*D)))
    a.jump('previous_ready',[v[k] for k,_ in fields]+[bp,rp,v['reset']])
    scalar_fields=fields+[(k,'i64') for k in ('bp','rp','reset')]
    v=a.block('previous_ready',scalar_fields)
    dest=a.add(a.c(FULL_PARTIALS),a.mul(v['i'],a.c(4)))
    status=a.call('credit_partials',v['w'],a.add(v['trace'],v['i']),v['bp'],v['rp'],dest,typ='u32')
    a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'combine',[v[k] for k,_ in scalar_fields],'invalid',[])
    v=a.block('combine',scalar_fields)
    at=a.add(v['trace'],v['i']);sp=a.add(v['state'],v['i'])
    gate=a.load(v['w'],a.add(at,a.c(16*D)));mix=a.load(v['w'],a.add(a.c(MIX_ADJOINT),v['i']))
    B=a.add(a.load(v['w'],sp),a.mul(a.c(6),a.qm(gate,mix)))
    R=a.load(v['w'],a.add(sp,a.c(D)))
    a.branch(a.all([a.cmp('le',a.abs(B),a.c(ADJOINT_LIMIT)),a.cmp('le',a.abs(R),a.c(ADJOINT_LIMIT))]),
             'pull_scalar',[v[k] for k,_ in scalar_fields]+[B,R,gate,mix],'invalid',[])
    pull_fields=scalar_fields+[(k,'i64') for k in ('B','R','gate','mix')]
    v=a.block('pull_scalar',pull_fields)
    at=a.add(v['trace'],v['i']);dest=a.add(a.c(FULL_PARTIALS),a.mul(v['i'],a.c(4)))
    part=lambda k:a.load(v['w'],a.add(dest,a.c(k)))
    drive=a.add(a.qm(v['B'],part(0)),a.qm(v['R'],part(1)))
    time=a.add(a.qm(v['B'],part(2)),a.qm(v['R'],part(3)))
    boundary=a.load(v['w'],a.add(at,a.c(15*D)))
    gate=a.qm(a.qm(a.qm(v['mix'],boundary),v['gate']),a.sub(a.c(Q),v['gate']))
    bp=a.qm(a.load(v['w'],a.add(at,a.c(8*D))),v['B'])
    rp=a.add(a.qm(a.load(v['w'],a.add(at,a.c(9*D))),v['B']),
             a.qm(a.load(v['w'],a.add(at,a.c(11*D))),v['R']))
    reset=a.cmp('eq',v['reset'],a.c(1));bp=a.select(reset,a.c(0),bp);rp=a.select(reset,a.c(0),rp)
    values=[drive,time,gate,bp,rp]
    valid=a.all([a.cmp('le',a.abs(x),a.c(ADJOINT_LIMIT)) for x in values])
    a.branch(valid,'store_scalar',[v[k] for k,_ in fields]+values,'invalid',[])
    v=a.block('store_scalar',fields+[(k,'i64') for k in ('drive','time','gate','bp','rp')])
    for name,start in (('drive',DRIVE_ADJOINT),('time',TIME_ADJOINT),('gate',GATE_ADJOINT)):
        a.store(v['w'],a.add(a.c(start),v['i']),v[name])
    a.store(v['w'],a.add(v['state'],v['i']),v['bp'])
    a.store(v['w'],a.add(v['state'],a.add(a.c(D),v['i'])),v['rp'])
    v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(D)),'scalar',[v[k] for k,_ in fields],'affine0',[v[k] for k,_ in base])
    for index,start in enumerate((DRIVE_ADJOINT,TIME_ADJOINT,GATE_ADJOINT)):
        v=a.block('affine'+str(index),base)
        if index==0:a.call('full_zero',v['w'],a.c(NORMAL_ADJOINT),a.c(D),typ=None)
        status=a.call('full_affine_backward',v['p'],v['w'],a.add(v['param'],a.c(index*(D*D+D))),
            v['trace'],a.c(start),a.c(NORMAL_ADJOINT),a.c(D),a.c(D),a.c(0),typ='u32')
        a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'rms' if index==2 else 'affine'+str(index+1),
                 [v[k] for k,_ in base],'invalid',[])
    v=a.block('rms',base)
    status=a.call('full_rms_backward',v['w'],a.c(LAYER_INPUT),v['trace'],a.c(NORMAL_ADJOINT),a.c(DY),typ='u32')
    a.ret(status);a.block('invalid',[]);a.end(a.c(3,'u32'))

    base=[('p','readbuf'),('w','mutbuf'),('n','i64'),('t','i64')]
    v=a.function('full_reverse_event',base,result='u32')
    for layer in reversed(range(L)):
        if layer!=L-1:v=a.block('layer'+str(layer),base)
        trace=a.add(a.c(HEADER_WORDS+layer*D*len(STATIONS)),a.mul(v['t'],a.c(TRACE_WORDS)))
        status=a.call('full_reverse_layer',v['p'],v['w'],v['t'],a.c(layer),
                      a.c(layout()[f'layer{layer}.drive'][0]),trace,a.c(INITIAL_ADJOINT_START+2*D*layer),typ='u32')
        a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'input' if layer==0 else 'layer'+str(layer-1),
                 [v[k] for k,_ in base],'invalid',[])
    v=a.block('input',base)
    features=a.add(a.c(EVENT_START+1),a.mul(v['t'],a.c(ROW_WORDS)))
    dest=a.add(a.c(INPUT_ADJOINT_START),a.mul(v['t'],a.c(INPUT)))
    status=a.call('full_affine_backward',v['p'],v['w'],a.c(PARAM_START),features,a.c(DY),dest,
                  a.c(D),a.c(INPUT),a.c(1),typ='u32')
    a.ret(status);a.block('invalid',[]);a.end(a.c(3,'u32'))
