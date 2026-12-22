"""Feature-only primal and genuine feature-cotangent pullback.

The state recurrence and reverse recurrence are copied from the SHA-pinned
sealed classifier. The CE/readout wrapper is removed; no targets, synthetic
labels, or probability assumptions enter the feature cotangent interface.
"""
import numpy as np
import sealed_classifier as original
BASE, LOWER, CELLS = original.BASE, original.LOWER, original.CELLS
EDGES, validate, links = original.EDGES, original.validate, original.links
HIDDEN = tuple(k for k in original.TRAINABLE if k not in ("readout","offset"))


class FeatureKernel(original.Network):
    def primal(self, p, x, record=False):
        validate(p)
        x = np.asarray(x, dtype=np.float64)
        if x.ndim != 3 or x.shape[2] != 5 or min(x.shape[:2]) < 1 or not np.isfinite(x).all():
            raise ValueError('Expected nonempty finite [batch,time,5] input')
        n, steps = x.shape[:2]
        state = np.zeros((n, CELLS, 26+self.age))
        state[..., :26] = self.geo['reset']
        s = np.broadcast_to(p['initial_boundary'], (n, CELLS)).copy()
        previous_control = np.broadcast_to(p['initial_control'], (n, CELLS)).copy()
        matrix = links(p)
        sigmoid = 1/(1+np.exp(-p['decay_raw']))
        gamma, gamma_prime = .2+3.8*sigmoid, 3.8*sigmoid*(1-sigmoid)
        fields, fields_u = self.value_fields(previous_control, derivative=record)
        tape, mass_error, minimum_state, events, coordinate_error = [], 0., 0., 0., 0.
        maximum_signal, boundary_min, boundary_max = 0., float('inf'), 0.
        for k in range(steps):
            moment = np.sum(state[..., None]*fields, axis=-2)
            drive = p['bias']+np.sum(moment*p['direct'], axis=-1)
            drive[:, :LOWER] += x[:, k]@p['input'].T
            q = 30*np.tanh(drive/30)
            velocity = 5*np.tanh((-gamma*s+p['boundary_bias']+np.sum(moment*p['boundary'], axis=-1))/5)
            control = q+s-s@matrix.T
            if self.arm == 'moving_boundary':
                control = control+velocity
            up, down, du, dd = self.base.rates(control)
            active = BASE.solve(up, down, state[..., :26], self.dt)
            event = self.dt*down[..., 0]*active[..., 0]
            new = np.concatenate([active+self.geo['reset']*state[..., 26, None],
                                  state[..., 27:], event[..., None]], axis=-1)
            if record:
                tape.append((state, moment, q, s, velocity, active, up, down, du, dd, fields, fields_u))
            if self.arm == 'moving_boundary':
                physical = .48-BASE.BETA*q+BASE.BETA*(s@matrix.T-s-velocity)
                coordinate_error = max(coordinate_error, float(np.max(abs(physical-(.48-BASE.BETA*control)))))
            maximum_signal = max(maximum_signal, float(np.max(abs(BASE.BETA*(s@matrix.T-s*np.diag(matrix))))))
            s = s+self.dt*velocity
            boundary = np.exp(BASE.BETA*s)
            boundary_min, boundary_max = min(boundary_min, float(boundary.min())), max(boundary_max, float(boundary.max()))
            state, previous_control = new, control
            fields, fields_u = self.value_fields(control, derivative=record)
            mass_error = max(mass_error, float(np.max(abs(state.sum(-1)-1))))
            minimum_state = min(minimum_state, float(state.min()))
            events += float(event.sum())
        final_moment = np.sum(state[..., None]*fields, axis=-2)
        feature = final_moment[:, LOWER:].reshape(n, 2*LOWER)
        if (not np.isfinite(feature).all() or not np.isfinite(s).all()
                or not np.isfinite([boundary_min,boundary_max]).all()
                or mass_error > 1e-9 or minimum_state < -1e-13):
            raise ArithmeticError("Finite-law invariant or boundary representation failed")
        result = dict(features=feature,final_state=state,final_boundary_state=s,
                      final_pricing_control=previous_control,final_value_fields=fields,
                      mass_error=mass_error,minimum_state=minimum_state,
                      coordinate_error=coordinate_error,events_per_cell=events/(n*CELLS),
                      max_intercell_level_signal=maximum_signal,
                      boundary_range=[boundary_min,boundary_max])
        context = None
        if record:
            context = dict(state=state,fields=fields,fields_u=fields_u,tape=tape,
                           matrix=matrix,gamma=gamma,gamma_prime=gamma_prime,x=x)
        return result,context

    def pullback(self, p, context, feature_cotangent):
        if context is None:
            raise ValueError("A recorded primal is required for a pullback")
        x = context["x"]
        n,steps = x.shape[:2]
        cotangent = np.asarray(feature_cotangent,dtype=np.float64)
        if cotangent.shape != (n,2*LOWER) or not np.isfinite(cotangent).all():
            raise ValueError("Expected a finite batch-by-feature cotangent")
        state,fields,fields_u = (context[k] for k in ("state","fields","fields_u"))
        tape,matrix,gamma,gamma_prime = (context[k] for k in ("tape","matrix","gamma","gamma_prime"))
        grad = {key:np.zeros_like(p[key]) for key in HIDDEN}
        moment_bar = np.zeros((n,CELLS,2))
        moment_bar[:,LOWER:] = cotangent.reshape(n,LOWER,2)
        state_bar = np.sum(moment_bar[..., None, :]*fields, axis=-1)
        control_bar = np.sum(state[..., None]*fields_u*moment_bar[..., None, :], axis=(-2, -1))
        boundary_bar = np.zeros((n, CELLS))
        input_bar = np.zeros_like(x)
        for k in range(steps-1, -1, -1):
            old, moment, q, s, velocity, active, up, down, du, dd, old_fields, old_fields_u = tape[k]
            pbar, agebar = state_bar[..., :26], state_bar[..., 26:]
            active_bar = pbar.copy()
            active_bar[..., 0] += self.dt*down[..., 0]*agebar[..., -1]
            old_active_bar = BASE.solve(up, down, active_bar, self.dt, transpose=True)
            old_age_bar = np.concatenate([(pbar@self.geo['reset'])[..., None], agebar[..., :-1]], axis=-1)
            ubar = control_bar+self.dt*(np.sum(old_active_bar*BASE.killed(active, du, dd), axis=-1)
                                         +agebar[..., -1]*dd[..., 0]*active[..., 0])
            velocity_bar = self.dt*boundary_bar+(ubar if self.arm == 'moving_boundary' else 0.)
            old_boundary_bar = boundary_bar+ubar@(np.eye(CELLS)-matrix)
            level_grad = -ubar.T@s
            grad['level'] += np.array([level_grad[i, j] for i, j in EDGES])
            prebar = ubar*(1-(q/30)**2)
            grad['input'] += prebar[:, :LOWER].T@x[:, k]
            input_bar[:, k] = prebar[:, :LOWER]@p['input']
            grad['bias'] += prebar.sum(0)
            grad['direct'] += np.sum(prebar[..., None]*moment, axis=0)
            moment_bar = prebar[..., None]*p['direct']
            vpre = velocity_bar*(1-(velocity/5)**2)
            grad['boundary_bias'] += vpre.sum(0)
            grad['boundary'] += np.sum(vpre[..., None]*moment, axis=0)
            grad['decay_raw'] -= np.sum(vpre*s, axis=0)*gamma_prime
            old_boundary_bar -= vpre*gamma
            moment_bar += vpre[..., None]*p['boundary']
            state_bar = (np.concatenate([old_active_bar, old_age_bar], axis=-1)
                         +np.sum(moment_bar[..., None, :]*old_fields, axis=-1))
            control_bar = np.sum(old[..., None]*old_fields_u*moment_bar[..., None, :], axis=(-2, -1))
            boundary_bar = old_boundary_bar
        grad['initial_boundary'] = boundary_bar.sum(0)
        grad['initial_control'] = control_bar.sum(0)
        if not all(np.isfinite(value).all() for value in grad.values()) or not np.isfinite(input_bar).all():
            raise ArithmeticError('Nonfinite adjoint')
        return grad,input_bar
