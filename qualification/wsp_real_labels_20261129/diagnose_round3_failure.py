"""One-parent training-only diagnosis of the predeclared secant rejection."""
import json
from pathlib import Path
import time
import numpy as np
import core
import round3_methods
from run_study import arrays, save, sha

here = Path(__file__).resolve().parent
protocol = json.loads((here/'ROUND3_PROTOCOL.json').read_text())
started = time.perf_counter()
data = arrays(137, 'basis.npz', protocol)
x, t, w = (data[k].astype('float64') for k in ('train','text','W0'))
y = data['train_y']; new = y < 36
z, (u, v, an, bn) = core.scores(x,t,w,cache=True); p = core.softmax(z)
q, full_gradient, _ = round3_methods.gradient_basis(x,t,y,w,p)
numeric, eps = core.forward_probe(x,t,w,q)
exact = []; perturbations = []
for direction in q:
    da, db = x@direction, t@direction
    du = (da-u*np.sum(da*u,axis=1,keepdims=True))/an
    dv = (db-v*np.sum(db*v,axis=1,keepdims=True))/bn
    j = 12*(du@v.T+u@dv.T); j -= j.mean(axis=1,keepdims=True)
    exact.append(j)
    perturbations.append(float(max(np.max(eps*np.linalg.norm(da,axis=1)/an[:,0]),
                                   np.max(eps*np.linalg.norm(db,axis=1)/bn[:,0]))))
exact = np.stack(exact,axis=-1)
residual = p[new]-np.eye(72)[y[new]]
projected = np.einsum('rij,ij->r',q,full_gradient)
ng = np.einsum('nck,nc->k',numeric[new],residual)/new.sum()
eg = np.einsum('nck,nc->k',exact[new],residual)/new.sum()
result = {'failed_protocol_sha256':sha(here/'ROUND3_PROTOCOL.json'),
          'initial_execution':'exit1 on parent137 Fisher projected-gradient numerical gate, before any round3 held decode or all-parent candidate seal',
          'original_failure_preserved':True, 'fitting_retry':False,
          'diagnostic_only':True, 'held_read':False, 'seed':137,
          'relative_secant_gradient_error':float(np.linalg.norm(ng-projected)/np.linalg.norm(projected)),
          'relative_exact_jvp_gradient_error':float(np.linalg.norm(eg-projected)/np.linalg.norm(projected)),
          'relative_secant_full_jacobian_error':float(np.linalg.norm(numeric-exact)/np.linalg.norm(exact)),
          'epsilon':eps, 'maximum_direction_relative_embedding_perturbations':perturbations,
          'diagnostic_forward_probes':32,'diagnostic_analytic_head_gradient_evaluations':1,
          'diagnostic_analytic_jvps':16,'diagnostic_wall_s':time.perf_counter()-started,
          'original_partial_work':{'parents_completed':0,'finite_training_probes':64,
              'analytic_head_gradient_evaluations':1,'lda_unsealed_in_memory_candidate_lost':True,
              'no_selected_heads_published':True,'failed_process_wall_time':'not captured'}}
save(here/'results_v3'/'FAILURE_DIAGNOSIS.json',result)
print(json.dumps(result,indent=1))
