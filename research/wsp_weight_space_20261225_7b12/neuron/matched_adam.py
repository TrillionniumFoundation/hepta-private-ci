"""Analytic-gradient Adam on the original Q147 safety problem; no new data."""
import math
from fractions import Fraction as F
import time


def loss_gradient(x, matrix, rhs, weights, np):
    """Derivative of weighted half squared hinge with respect to Q weights."""
    violation = np.maximum(rhs-matrix@x, 0.0)
    weighted = weights*violation
    return float(.5*violation@weighted), -(matrix.T@weighted)


def qualify_gradient(np):
    matrix = np.array([[1., -2., .5], [0., 3., -1.], [-2., 0., 1.]])
    rhs, weights = np.array([.2, -.7, .4]), np.array([.2, .3, .5])
    x = np.array([.03, -.04, .01])
    loss, grad = loss_gradient(x, matrix, rhs, weights, np)
    numerical = []
    for j in range(3):
        d = np.zeros(3)
        d[j] = 2**-20
        high = loss_gradient(x+d, matrix, rhs, weights, np)[0]
        low = loss_gradient(x-d, matrix, rhs, weights, np)[0]
        numerical.append((high-low)/(2*d[j]))
    error = float(np.max(np.abs(grad-numerical)))
    assert error < 1e-10
    return dict(completed=True, loss=loss, maximum_gradient_error=error,
                real_model_forwards=0, real_weight_updates=0, entropy_calls=0)


class SafetyProblem:
    """Both-law parent witnesses, target and radius are inherited from QP."""

    def __init__(self, arrays, target, np, epsilon=F(1, 2**20),
                 tie=F(1, 2**30), guard=F(1, 2**30)):
        self.np, self.a, self.target = np, arrays, target
        self.H, self.z0 = arrays['H'], arrays['scores']
        self.root, self.want = int(target['root_index']), int(target['target'])
        self.epsilon, self.tie, self.guard = epsilon, tie, guard
        self.ri, self.bad = np.nonzero(arrays['union'])
        keep = self.ri != self.root
        self.ri, self.bad = self.ri[keep], self.bad[keep]
        self.good = arrays['actions'][self.ri]
        gaps = self.z0[self.ri, self.good]-self.z0[self.ri, self.bad]
        margins = np.where(self.bad < self.good, np.minimum(float(tie), gaps/2), 0.)
        assert np.all(gaps >= margins)
        editable = np.isin(self.good, (1, 2, 3)) | np.isin(self.bad, (1, 2, 3))
        self.margins = margins+np.where(editable, float(guard), 0.)
        self.root_specs = [tuple(row['spec']) for row in target['root_rows']]

    def row(self, spec, buffer):
        kind, state, good, bad = spec
        np = self.np
        vector = np.zeros(147)
        for action, sign in ((good, 1), (bad, -1)):
            if action in (1, 2, 3):
                vector[(action-1)*49:action*49] += sign*self.H[state]
        gap = F(float(self.z0[state, good]))-F(float(self.z0[state, bad]))
        margin = self.epsilon if kind == 'root' else (
            min(self.tie, gap/2) if bad < good else F(0))
        if kind == 'safety' and np.any(vector):
            margin += self.guard
        rhs, norm = margin-gap, float(np.linalg.norm(vector))
        if norm == 0:
            assert rhs <= 0, 'uneditable contradictory row'
            return None
        # Extra training margin is frozen in the grid; never relaxes gates.
        return vector/norm, float(rhs)/norm+buffer

    def scan(self, x):
        np = self.np
        z = self.z0.copy()
        z[:, 1:4] += self.H@x.reshape(3, 49).T
        violations = self.margins-(z[self.ri, self.good]-z[self.ri, self.bad])
        root_violation = max(float(self.epsilon)-(z[self.root, self.want]-z[self.root, j])
            for j in np.flatnonzero(self.a['masks'][self.root]) if j != self.want)
        indices = np.flatnonzero(violations > 2**-40)
        ordered = indices[np.lexsort((self.bad[indices], self.ri[indices], -violations[indices]))]
        return dict(root_max_violation=float(root_violation),
                    safety_max_violation=float(np.max(violations)),
                    violated_rows=len(indices)), ordered

    def cached_gate(self, x, radius):
        np, a = self.np, self.a
        theta = a['theta0']+x.reshape(3, 49)
        w = np.concatenate((theta[:, :48], a['belief_w2'][None, :]), axis=0)
        b = np.r_[theta[:, 48], a['belief_b2']]
        # Actual complete-head matvec order; final original Actor still needed.
        out = np.asarray([w@h[:48]+b for h in self.H])
        assert np.array_equal(out[:, 3].view('u8'), a['out'][:, 3].view('u8'))
        belief = 1/(1+np.exp(-np.clip(out[:, 3], -700, 700)))
        scores = np.column_stack((np.zeros(len(out)), out[:, :3], 1-2*belief, 2*belief-1))
        actions = np.argmax(np.where(a['masks'], scores, -np.inf), axis=1).astype('u1')
        norm2 = sum(((F(float(u))-F(float(v)))**2
                     for u, v in zip(theta.flat, a['theta0'].flat)), F(0))
        bad = {law: int(mask[np.arange(len(actions)), actions].sum())
               for law, mask in a['bad'].items()}
        passed = norm2 <= radius*radius and int(actions[self.root]) == self.want and not any(bad.values())
        return dict(passed=passed, exact_norm_squared=str(norm2), bad_counts=bad,
                    actual_root_action=int(actions[self.root]), desired_root_action=self.want,
                    within_radius=norm2 <= radius*radius, belief_bits_unchanged=True), theta, actions


def optimize(problem, cfg, radius, np):
    """Fixed cutting planes with genuine bias-corrected Adam gradients."""
    started, cpu = time.monotonic(), time.process_time()
    x, m, v = np.zeros(147), np.zeros(147), np.zeros(147)
    beta1, beta2, epsilon = .9, .999, 1e-8
    specs = [s for s in problem.root_specs if problem.row(s, cfg['buffer']) is not None]
    known, trace, steps = set(specs), [], 0
    gradient_rows, cached_gate_calls = 0, 0
    gate = dict(passed=False)
    reason = 'fixed_round_budget_exhausted'
    for round_index in range(cfg['rounds']):
        rows = [problem.row(s, cfg['buffer']) for s in specs]
        matrix, rhs = np.stack([r[0] for r in rows]), np.array([r[1] for r in rows])
        root_rows = np.array([s[0] == 'root' for s in specs])
        weights = np.zeros(len(specs))
        weights[root_rows] = 1/max(1, int(root_rows.sum()))
        weights[~root_rows] = 1/max(1, int((~root_rows).sum()))
        for step in range(cfg['steps_per_round']):
            loss, gradient = loss_gradient(x, matrix, rhs, weights, np)
            assert math.isfinite(loss) and np.all(np.isfinite(gradient))
            steps += 1
            gradient_rows += len(specs)
            m = beta1*m+(1-beta1)*gradient
            v = beta2*v+(1-beta2)*gradient*gradient
            schedule = .01+.99*.5*(1+math.cos(math.pi*step/cfg['steps_per_round']))
            x -= cfg['learning_rate']*schedule*(m/(1-beta1**steps))/(np.sqrt(v/(1-beta2**steps))+epsilon)
            norm = float(np.linalg.norm(x))
            if norm > float(radius):
                x *= math.nextafter(float(radius), 0.)/norm
        scan, ordered = problem.scan(x)
        trace.append(dict(round=round_index, active_rows=len(specs), loss=loss,
                          gradient_steps=steps, **scan))
        if scan['root_max_violation'] <= 2**-40 and not scan['violated_rows']:
            gate, _, _ = problem.cached_gate(x, radius)
            cached_gate_calls += 1
            if gate['passed']:
                reason = 'cached_gate_passed_requires_original_Actor_and_exact_PMF'
                break
        additions = []
        for index in ordered:
            spec = ('safety', int(problem.ri[index]), int(problem.good[index]), int(problem.bad[index]))
            if spec not in known:
                known.add(spec)
                additions.append(spec)
                if len(additions) == cfg['cuts_per_round']:
                    break
        if len(specs)+len(additions) > cfg['max_active_rows']:
            reason = 'fixed_active_constraint_budget_exhausted'
            break
        specs.extend(additions)
    gate, theta, actions = problem.cached_gate(x, radius)
    cached_gate_calls += 1
    gate['affine_contract_passed'] = scan['root_max_violation'] <= 2**-40 and not scan['violated_rows']
    gate['passed'] = bool(gate['passed'] and gate['affine_contract_passed'])
    result = dict(schema='hepta-matched-analytic-adam-attempt-v1', target=problem.target['id'],
        configuration=cfg, completed=True, gate=gate, termination_reason=reason, trace=trace,
        gradient_steps=steps, neural_weight_gradient_evaluations=steps, real_Adam_updates=steps,
        gradient_constraint_rows=gradient_rows, affine_forward_constraint_rows=gradient_rows,
        all_state_affine_scan_rows=len(problem.H)*len(trace),
        full_safety_constraint_scans=len(problem.ri)*len(trace),
        actual_cached_full_head_rows=len(problem.H)*cached_gate_calls,
        has_autograd=False, optimizer='bias-corrected Adam with radius projection',
        all_source_information_same_as_QP=True, initialization='zero edit to E6',
        QP_solution_used=False, new_worlds=0, confirmation_worlds_read=0,
        no_infeasibility_claim=True, CPU_seconds=time.process_time()-cpu,
        wall_seconds=time.monotonic()-started)
    return result, theta, actions


def frozen_grid():
    return [dict(learning_rate=lr, buffer=buffer, rounds=32, steps_per_round=256,
                 cuts_per_round=32, max_active_rows=1024)
            for lr in (.001, .01) for buffer in (2**-20, 2**-16)]


def qualify_layout147(np):
    hidden=np.r_[np.arange(48,dtype=float)/53.,1.]
    x=(np.arange(147,dtype=float)-73)/10000.
    arrays=dict(H=hidden[None,:],scores=np.array([[0.,.1,.2,.3,-.4,.4]]),
                union=np.zeros((1,6),dtype=bool),actions=np.array([5]),masks=np.ones((1,6),dtype=bool))
    target=dict(root_index=0,target=5,root_rows=[])
    problem=SafetyProblem(arrays,target,np)
    score_change=np.r_[0.,x.reshape(3,49)@hidden,0.,0.]
    errors=[]
    for good in range(6):
        for bad in range(6):
            if good==bad:continue
            row=np.zeros(147)
            for action,sign in ((good,1),(bad,-1)):
                if action in (1,2,3):row[(action-1)*49:action*49]+=sign*hidden
            if np.any(row):
                normalized,_=problem.row(('root',0,good,bad),0.)
                assert np.max(np.abs(normalized-row/np.linalg.norm(row)))<1e-15
            errors.append(abs(float(row@x)-(score_change[good]-score_change[bad])))
    assert max(errors)<1e-12
    return dict(completed=True,dimension=147,action_pairs=len(errors),maximum_gap_error=max(errors),
                fixed_actions=[0,4,5],bias_coordinates=[48,97,146],new_worlds=0,real_weight_updates=0)
