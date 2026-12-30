"""Forward tangent of the fixed-body retained qvi_batch 16-step trace.

No q.step, q.rollout or q.pullback is called. This is a new F64 implementation
of the real-arithmetic derivative, not a derivative or accuracy proof of RNE.
The fixed parameter/branch/retained trace qualification is external.
"""
import dg_contract as C


def trace_direction(trace,initial_direction,input_direction):
    import numpy as np
    import qvi_batch as q
    import natural400_adaptive_actor_core as core
    from natural400_common import owned
    C.need(len(trace.steps)==16 and trace.inputs.shape==(16,1,5)
           and trace.parameters.shape==(76,), 'Actual complete fixed-body16 trace')
    C.need(type(initial_direction) is dict and set(initial_direction)==set(C.STATE_NAMES), 'Full400 tangent')
    for key,shape in zip(C.STATE_NAMES,C.STATE_SHAPES):
        C.need(initial_direction[key].shape==shape and np.all(np.isfinite(initial_direction[key])), 'Finite initial tangent')
    C.need(input_direction.shape==(16,1,5) and np.all(np.isfinite(input_direction)), 'Full sixteen input directions')
    before=core.trace_id(trace);p=trace.parameters
    db,dactive,dage,descape=(np.array(initial_direction[k],dtype='<f8',copy=True) for k in C.STATE_NAMES)
    gains=np.logaddexp(0,p[28:44].reshape(8,2))*np.asarray([-1.,1.])
    records=[]
    for tick,step in enumerate(trace.steps):
        old=trace.state(tick)
        # Independent forward expansion of the two observation derivatives.
        hit=np.exp(-q.KAPPA*(q.RESET-old.boundary))
        psi=hit*(2-hit);psi_b=2*q.KAPPA*hit*(1-hit)
        den=1-q.DELTA*psi
        amplitude=q.MISSING/den;amplitude_b=q.MISSING*q.DELTA*psi_b/(den*den)
        intervention=q.Q/q.R*(old.boundary+q.SIGMA*q.SIGMA*q.KAPPA/(2*q.R))
        reset=intervention+q.Q/(q.R*q.KAPPA)*(q.KAPPA*(q.RESET-old.boundary)
                                            +np.expm1(-q.KAPPA*(q.RESET-old.boundary)))
        reset_b=q.Q/q.R*hit
        weighted=old.age@q.WAITING;dweighted=dage@q.WAITING
        mass=old.age.sum(2);dmass=dage.sum(2)
        dc=dactive@q.CALL+(dweighted*reset+weighted*reset_b*db
            -dmass*intervention-mass*(q.Q/q.R)*db)/q.SCALE
        dr=amplitude_b*db*(old.active@q.PSI+weighted*psi)
        dr+=amplitude*(dactive@q.PSI+dweighted*psi+weighted*psi_b*db)
        dobs=np.stack((dc,dr),axis=2)
        dnormalized=2*db/q.SPAN
        ddrive=np.sum(dobs*gains,axis=2)+dnormalized*p[44:52]
        ddrive[:,:4]+=input_direction[tick]@p[:20].reshape(4,5).T
        ddrive[:,4:]+=dnormalized[:,:4]@p[52:68].reshape(4,4).T
        exp=np.exp(-np.abs(step.drive));sigmoid_prime=exp/(1+exp)**2
        dvelocity=q.RELAXATION*(q.SPAN*sigmoid_prime*ddrive-db)
        next_boundary=db+q.DT*dvelocity
        relative=q.MU-step.velocity
        right=q.DIFFUSION/q.SPACING**2+relative/(2*q.SPACING)
        left=q.DIFFUSION/q.SPACING**2-relative/(2*q.SPACING)
        dright=-dvelocity/(2*q.SPACING);dleft=dvelocity/(2*q.SPACING)
        stay=np.broadcast_to((1-q.DT*(right+left))[:,:,None],old.active.shape).copy()
        stay[:,:,0]=1-q.DT*(right+q.KILL);stay[:,:,-1]=1-q.DT*(left+q.KILL)
        dstay=np.zeros_like(stay)
        dstay[:,:,0]=-q.DT*dright;dstay[:,:,-1]=-q.DT*dleft
        next_active=dactive*stay+old.active*dstay
        next_active[:,:,1:]+=q.DT*(dright[:,:,None]*old.active[:,:,:-1]+right[:,:,None]*dactive[:,:,:-1])
        next_active[:,:,:-1]+=q.DT*(dleft[:,:,None]*old.active[:,:,1:]+left[:,:,None]*dactive[:,:,1:])
        # Original cardinal deposit derivative is a fixed local scalar helper,
        # shared with the source formula, not an independent native proof.
        deposition,deposition_b=q.deposition(step.state.boundary)
        next_active+=dage[:,:,0,None]*deposition+old.age[:,:,0,None]*deposition_b*next_boundary[:,:,None]
        next_age=np.concatenate((dage[:,:,1:],(q.DT*q.KILL*dactive[:,:,0])[:,:,None]),axis=2)
        next_escape=descape+q.DT*q.KILL*dactive[:,:,-1]
        db,dactive,dage,descape=next_boundary,next_active,next_age,next_escape
        C.need(all(np.all(np.isfinite(x)) for x in (db,dactive,dage,descape)), 'Finite actual forward tangent')
        records.append({'tick':tick,'observations_direction':owned(dobs),'drive_direction':owned(ddrive),
            'velocity_direction':owned(dvelocity),'state_direction':{k:owned(a) for k,a in zip(C.STATE_NAMES,(db,dactive,dage,descape))},
            'CFL_margin':float(min(right.min(),left.min(),stay.min())),
            'mass_direction_sum_diagnostic':owned(dactive.sum(2)+dage.sum(2)+descape)})
    C.need(core.trace_id(trace)==before,'Actual retained trajectory unchanged by tangent calculation')
    return {'trace_identity':before,
        'initial_direction':{k:owned(initial_direction[k]) for k in C.STATE_NAMES},
        'input_direction':owned(input_direction),
        'state_direction':{k:owned(a) for k,a in zip(C.STATE_NAMES,(db,dactive,dage,descape))},
        'ticks':tuple(records),'q_step_calls':0,'q_rollout_calls':0,'q_pullback_calls':0,
        'fixed_body_parameters':True,'primitive_error_qualification':None,'actual':None}
