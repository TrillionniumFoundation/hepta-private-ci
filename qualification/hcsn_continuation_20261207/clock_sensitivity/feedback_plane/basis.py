"""Source-defined effective self/cross recurrent blocks, independent of labels."""
import numpy as np


def directions(recurrent):
    if recurrent.shape!=(8,24):raise ValueError('source population layout must be 8 x (8 x 3)')
    blocks=recurrent.reshape(8,8,3)
    mask=np.broadcast_to(np.eye(8,dtype=bool)[:,:,None],blocks.shape)
    parts=(np.where(mask,blocks,0.).reshape(8,24),np.where(mask,0.,blocks).reshape(8,24))
    norms=[float(np.linalg.norm(p)) for p in parts]
    if any(n==0 for n in norms):raise ValueError('source block lacks a defined direction')
    matrix=np.asarray([p/n for p,n in zip(parts,norms)])
    gram=matrix.reshape(2,-1)@matrix.reshape(2,-1).T
    if abs(gram-np.eye(2)).max()>1e-14:raise ArithmeticError('unequal or overlapping perturbation budgets')
    return matrix,{'self_entries':24,'cross_entries':168,'base_frobenius':float(np.linalg.norm(recurrent)),
        'block_frobenius':norms,'basis_gram':gram.tolist(),'parameter_metric':'effective recurrent Frobenius norm'}


def cone(gradients,errors):
    g=np.asarray(gradients,float);e=np.asarray(errors,float)
    norms=np.linalg.norm(g,axis=1)
    if np.any(norms==0):
        return {'strict_nonempty':False,'usable':False,'reason':'zero gradient blocks strict descent'}
    unit=g/norms[:,None];candidates=[-row for row in unit]
    for i in range(len(unit)):
        for j in range(i):
            difference=unit[i]-unit[j]
            if np.linalg.norm(difference)>0:
                perpendicular=np.array([-difference[1],difference[0]])
                perpendicular/=np.linalg.norm(perpendicular)
                candidates.extend((perpendicular,-perpendicular))
    margins=[float(np.min(-unit@d)) for d in candidates]
    chosen=int(np.argmax(margins));d=candidates[chosen];projected=g@d
    uncertainty=e@abs(d);margin=margins[chosen]
    numerical=bool(np.all(-projected>10*uncertainty))
    return {'strict_nonempty':margin>0,'usable':bool(margin>=.05 and numerical),
        'angular_margin':margin,'direction':d.tolist(),'directional_derivatives':projected.tolist(),
        'empirical_fd_uncertainty':uncertainty.tolist(),'empirical_sign_margin_pass':numerical,
        'analytic_candidate_count':len(candidates),'floating_point_not_interval_certificate':True}
