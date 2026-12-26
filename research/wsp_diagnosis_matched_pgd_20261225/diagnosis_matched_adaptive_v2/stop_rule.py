"""Current-state exact stopping bound; no access to a direct answer."""
import math
import time
import matched_core as core
from bounds import distance_bound, rounding_cells


def state_bound(stats, D, rows, R):
    d = [[core.fq(v) for v in row] for row in D]
    r = core.fq(R)
    d2 = sum(v*v for row in d for v in row)
    assert r > 0 and d2 <= r*r
    G, N = stats['G_exact'], stats['N_exact']
    width = stats['d']
    g = [[sum(row[i]*G[i][j] for i in range(width))-N[index][j]
          for j in range(width)] for row,index in zip(d,rows)]
    g2 = sum(v*v for row in g for v in row)
    assert g2 > 0, 'ACTIVE_BALL_FIXED_PROBLEM_REQUIRES_NONZERO_GRADIENT'
    proposed = math.sqrt(float(g2))/R
    assert math.isfinite(proposed) and proposed > 0
    multiplier = core.fq(proposed)
    residual2 = sum((g[a][j]+multiplier*d[a][j])**2
                    for a in range(len(rows)) for j in range(width))
    radial = multiplier*(r*r-d2)/2
    stationary = residual2/(2*multiplier)
    dot = sum(d[a][j]*g[a][j] for a in range(len(rows)) for j in range(width))
    assert radial >= 0 and stationary >= 0
    assert radial+stationary == dot+multiplier*r*r/2+g2/(2*multiplier)
    objective = stats['C_exact']+(dot-sum(d[a][j]*N[index][j]
                 for a,index in enumerate(rows) for j in range(width)))/2
    return {'bound':radial+stationary,'radius_slack_term':radial,
            'stationarity_term':stationary,'lambda':multiplier,
            'exact_gradient_norm2':g2,'exact_D_norm2':d2,
            'exact_objective':objective}


def evaluate(stats, W, D, rows, info, eta):
    started=time.process_time(); wall=time.perf_counter()
    before=D.tobytes()
    scalars=state_bound(stats,D,rows,info['radius'])
    portable={k:core.rr(v) for k,v in scalars.items()}
    distance=distance_bound(portable,info['radius'],eta,stats['g2'],
                            sum(stats['n2_rows'][i] for i in rows))
    edited,serialization=core.serialize_candidate(W,D,rows,info)
    cells=rounding_cells(W,D,edited,rows,info['radius'],distance['distance2_upper'])
    assert D.tobytes()==before
    evidence={'scalars':scalars,'distance':distance,'cells':cells,
              'serialization':serialization,'stop_proved':bool(cells['all_editable_cells_proved']),
              'direct_answer_read':False,'direct_optimal_multiplier_read':False,
              'new_exact_gradient_evaluations':1,'new_model_calls':0,
              'CPU_seconds':time.process_time()-started,'wall_seconds':time.perf_counter()-wall}
    return edited,evidence
