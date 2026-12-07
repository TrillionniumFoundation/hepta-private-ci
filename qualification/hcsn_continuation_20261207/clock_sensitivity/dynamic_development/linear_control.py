"""State-matched ordinary linear reservoir with a fixed contraction normalization."""
import numpy as np


def forward(model,params,x):
    if model.arm!='tanh':raise ValueError('use the same 8 x 28 ordinary-state geometry')
    state=model.initial(len(x))
    hidden=np.asarray(model.features,dtype=float)
    recurrent=np.asarray(params['recurrent'],dtype=float)
    # Exactly the same 8 x 5 input, eight biases and 8 x 24 recurrent coefficients.
    # A deterministic normalization bounds the feedback proposal, without fitting.
    mapping=np.einsum('kpr,jr->kpj',recurrent.reshape(8,8,3),hidden)
    gain=float(np.max(abs(model.gain)))/10
    raw_bound=gain*float(abs(mapping).sum(axis=(1,2)).max())
    scale=min(1.,.25/max(raw_bound,1e-300))
    effective=recurrent*scale
    tau=np.geomspace(.05,2.,28)
    half_alpha=-np.expm1(-.5*model.dt/tau)
    alpha=-np.expm1(-model.dt/tau)
    for step in range(x.shape[1]):
        external=x[:,step]@params['input'].T+params['bias']
        observation=(state@hidden).reshape(len(x),24)
        drive=(external+observation@effective.T)/10
        proposal=drive[...,None]*model.gain+model.threshold+.5*state
        half=(1-half_alpha)*state+half_alpha*proposal
        observation=(half@hidden).reshape(len(x),24)
        drive=(external+observation@effective.T)/10
        proposal=drive[...,None]*model.gain+model.threshold+.5*half
        state=(1-alpha)*state+alpha*proposal
    if not np.isfinite(state).all():raise ArithmeticError('nonfinite ordinary linear state')
    return {'features':(state@hidden).reshape(len(x),24),
        'state_scalars':224,'stored_hidden_coefficients':240,'effective_hidden_coefficients':232,
        'recurrent_normalization':scale,'proposal_state_linf_bound':.5+raw_bound*scale,
        'new_state_parameter_updates':0}
