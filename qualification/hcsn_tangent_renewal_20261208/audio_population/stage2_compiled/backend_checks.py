"""Fixed, synthetic, no-update gates for the declared native substitutions."""
import numpy as np


def maximum_error(a,b):
    return float(np.max(np.abs(a-b)))


def chain(model,theta,x,bar):
    logits,cache,diagnostics=model.forward(theta,x,True)
    gradient,input_bar,initial_bar=model.backward(theta,cache,bar)
    return logits,diagnostics,gradient,input_bar,initial_bar,cache['final_state']


def validate_backend(kernels,candidate_audio,reference_audio,reference_batch,reference_core,protocol):
    """Use only fresh synthetic arrays and private random generators; no fitting."""
    rng=np.random.default_rng(2026120804)
    limits=protocol['backend_gates']
    endpoints=np.array([-1e8,-50.,-.001,0.,.001,50.,1e8])
    z=np.concatenate([endpoints,np.nextafter(endpoints,np.inf),np.nextafter(endpoints,-np.inf),
                      rng.uniform(-60,60,128),rng.uniform(-.002,.002,128)])
    ref_value,ref_derivative=reference_core.bernoulli_with_derivative(z)
    value,derivative=kernels.bernoulli(z)
    primitive={
        'bernoulli_scaled_value_error':float(np.max(np.abs(ref_value-value)/(1+np.abs(ref_value)))),
        'bernoulli_derivative_error':maximum_error(ref_derivative,derivative),
        'scalar_shape_preserved':kernels.bernoulli(0.)[0].shape==()}
    grid=reference_core.Grid(cells=32,delay_steps=60,dt=1.755/60)
    boundary=np.concatenate([np.linspace(-1.999,.799,64),[-.8,-.4]])
    rs,rb=reference_core.reset_source(boundary,grid);cs,cb=kernels.reset(boundary,grid)
    primitive.update(reset_source_error=maximum_error(rs,cs),reset_db_error=maximum_error(rb,cb),
                     reset_mass_error=float(np.max(np.abs(cs.sum(axis=1)-1))))
    lower=-rng.uniform(0,3,(2,3,31));upper=-rng.uniform(0,3,(2,3,31))
    diagonal=np.ones((2,3,32));diagonal[...,:-1]-=lower;diagonal[...,1:]-=upper
    rhs=rng.normal(size=diagonal.shape)
    primitive['thomas_errors']={}
    for transpose in (False,True):
        expected=reference_batch.tridiagonal_solve(lower,diagonal,upper,rhs,transpose)
        actual=kernels.solve(lower,diagonal,upper,rhs,transpose)
        primitive['thomas_errors'][str(transpose)]=maximum_error(expected,actual)
    primitive['rejections']={}
    for name,operation in (
        ('nonfinite_bernoulli',lambda:kernels.bernoulli(np.array([np.nan]))),
        ('nonpositive_pivot',lambda:kernels.solve(np.zeros((1,3)),np.zeros((1,4)),
                                                np.zeros((1,3)),np.ones((1,4))))):
        try:operation()
        except ArithmeticError:primitive['rejections'][name]=True
        else:primitive['rejections'][name]=False
    reference=reference_audio.PopulationAudio(seed=271)
    candidate=candidate_audio.PopulationAudio(seed=271)
    initial=reference.copy_initial_theta();candidate_initial=candidate.copy_initial_theta()
    initial_equal=all(np.array_equal(v,candidate_initial[k]) for k,v in initial.items())
    theta={k:v+rng.normal(0,.05,v.shape) for k,v in initial.items()}
    x=rng.normal(size=(3,6,16));bar=rng.normal(size=(3,10))
    ref=chain(reference,theta,x,bar);cand=chain(candidate,theta,x,bar)
    errors={'logits':maximum_error(ref[0],cand[0]),
            'features':maximum_error(ref[1]['features'],cand[1]['features']),
            'emission':maximum_error(ref[1]['emitted_total'],cand[1]['emitted_total']),
            'input_gradient':maximum_error(ref[3],cand[3])}
    errors.update({'parameter_'+k:maximum_error(ref[2][k],cand[2][k]) for k in theta})
    for role,index in (('initial_gradient',4),('final_state',5)):
        errors.update({role+'_'+k:maximum_error(getattr(ref[index],k),getattr(cand[index],k))
                       for k in ('active','refractory','coordinate')})
    direction={k:rng.normal(0,.1,v.shape) for k,v in theta.items()};dx=rng.normal(0,.1,x.shape)
    analytic=sum(float(np.sum(cand[2][k]*v)) for k,v in direction.items())+float(np.sum(cand[3]*dx))
    finite=[]
    for h in limits['joint_finite_difference_steps']:
        plus={k:v+h*direction[k] for k,v in theta.items()};minus={k:v-h*direction[k] for k,v in theta.items()}
        fd=float(np.sum((candidate.forward(plus,x+h*dx)[0]-candidate.forward(minus,x-h*dx)[0])*bar)/(2*h))
        finite.append({'step':h,'absolute_error':abs(fd-analytic)})
    result={'scope':'Fixed synthetic primitive and complete-chain checks, no optimizer update or data file decoding.',
        'initial_theta_equal':initial_equal,'primitive':primitive,'chain_absolute_errors':errors,
        'joint_finite_difference':finite,'maximum_mass_drift':cand[1]['maximum_mass_drift'],
        'minimum_mass':min(cand[1]['minimum_active_mass'],cand[1]['minimum_refractory_mass']),
        'original_module_bindings_unchanged':reference_audio.batch_fv is reference_batch and
            reference_batch.bernoulli_with_derivative is reference_core.bernoulli_with_derivative}
    result['passed']=(initial_equal and primitive['scalar_shape_preserved'] and
        all(primitive['rejections'].values()) and result['original_module_bindings_unchanged'] and
        primitive['bernoulli_scaled_value_error']<=limits['bernoulli_scaled_value_max'] and
        primitive['bernoulli_derivative_error']<=limits['bernoulli_derivative_max'] and
        primitive['reset_source_error']<=limits['reset_source_max'] and
        primitive['reset_db_error']<=limits['reset_db_max'] and
        primitive['reset_mass_error']<=limits['reset_mass_max'] and
        max(primitive['thomas_errors'].values())<=limits['thomas_max'] and
        max(errors.values())<=limits['chain_max'] and
        min(v['absolute_error'] for v in finite)<=limits['best_joint_fd_max'] and
        result['maximum_mass_drift']<=limits['mass_drift_max'] and result['minimum_mass']>=0)
    return result
