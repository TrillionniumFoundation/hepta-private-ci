"""A fixed quadratic readout objective and separate scalar credit computation."""
import numpy as np

RIDGE=1e-4
MESH_PENALTY=10.
MESH_LIMIT=1e-4


def normalization(feature,target):
    center=feature.reshape(-1,28).mean(0)
    scale=feature.reshape(-1,28).std(0)
    scale=np.where(scale==0,1.,scale)
    output_scale=np.sqrt(np.mean(target**2,axis=(0,1)))
    if np.any(output_scale<=0):raise ValueError('nonzero training target scale required')
    return center,scale,output_scale


def matrices(feature,tangent,center,scale):
    z=(feature-center)/scale;e=tangent/scale
    design=np.column_stack((z.reshape(-1,28),np.ones(z.shape[0]*z.shape[1])))
    derivative=np.column_stack((e.reshape(-1,28),np.zeros(e.shape[0]*e.shape[1])))
    mesh=np.column_stack(((z[:3]-z[3:]).reshape(-1,28),np.zeros(3*z.shape[1])))
    mesh_derivative=np.column_stack(((e[:3]-e[3:]).reshape(-1,28),np.zeros(3*e.shape[1])))
    return design,derivative,mesh,mesh_derivative


def fit_credit(feature,tangent,target,center,scale,output_scale):
    design,derivative,mesh,mesh_derivative=matrices(feature,tangent,center,scale)
    y=(target/output_scale).reshape(-1,4)
    penalty=np.diag(np.r_[np.ones(28),0.])
    augmented=np.vstack((design/np.sqrt(len(y)),np.sqrt(RIDGE)*penalty,
        np.sqrt(MESH_PENALTY/len(mesh))*mesh))
    rhs=np.vstack((y/np.sqrt(len(y)),np.zeros((29+len(mesh),4))))
    weights=np.linalg.lstsq(augmented,rhs,rcond=None)[0]
    residual=design@weights-y;direction=derivative@weights
    difference=mesh@weights;difference_direction=mesh_derivative@weights
    loss=float(np.mean(residual**2)+RIDGE*np.sum(weights[:-1]**2)/4+MESH_PENALTY*np.mean(difference**2))
    gradient=float(2*np.mean(residual*direction)+2*MESH_PENALTY*np.mean(difference*difference_direction))
    curvature=float(2*np.mean(direction**2)+2*MESH_PENALTY*np.mean(difference_direction**2))
    prediction=(design@weights).reshape(*target.shape)*output_scale
    return {'weights':weights,'loss':loss,'gradient':gradient,'surrogate_curvature':curvature,
        'prediction':prediction,'training_data_nmse':float(np.mean(residual**2)),
        'mesh_nmse':np.mean(difference.reshape(3,len(feature[0]),4)**2,axis=1).tolist(),
        'maximum_mesh_nmse':float(np.max(np.mean(difference.reshape(3,len(feature[0]),4)**2,axis=1))),
        'raw_feature_weight_norm':np.linalg.norm(weights[:-1]*output_scale/scale[:,None],axis=0).tolist(),
        'normal_equation_residual':float(abs(augmented.T@(augmented@weights-rhs)).max())}


def observe(feature,target,weights,center,scale,output_scale):
    value=(((feature-center)/scale)@weights[:-1]+weights[-1])*output_scale
    mse=np.mean((value-target)**2,axis=1)
    zero=np.mean(target**2,axis=1)
    mesh=np.mean(((value[:3]-value[3:])/output_scale)**2,axis=1)
    return {'prediction':value,'mse':mse.tolist(),'nmse':(mse/zero).tolist(),
        'worst_nmse':float(np.max(mse/zero)),'mean_nmse':float(np.mean(mse/zero)),
        'mesh_nmse':mesh.tolist(),'maximum_mesh_nmse':float(mesh.max())}


def local_observability(feature,tangent,target,weights,center,scale,output_scale):
    design,derivative,_,_=matrices(feature,tangent,center,scale)
    u,singular,_=np.linalg.svd(design,full_matrices=False)
    rank=int(np.sum(singular>singular[0]*1e-10));u=u[:,:rank]
    project=lambda value:u@(u.T@value)
    novel=derivative-project(derivative)
    y=(target/output_scale).reshape(-1,4)
    residual=design@weights-y;direction=derivative@weights
    return {'singular_values':singular.tolist(),'rank_cutoff_relative':1e-10,'numerical_feature_rank':rank,
        'eligibility_norm':float(np.linalg.norm(derivative)),
        'novel_eligibility_norm_fraction':float(np.linalg.norm(novel)/max(np.linalg.norm(derivative),1e-300)),
        'initial_linear_readout_span_residual_nmse':float(np.mean((y-project(y))**2)),
        'novel_prediction_direction_norm':float(np.linalg.norm(novel@weights)),
        'residual_prediction_direction_cosine':float(np.sum(residual*direction)/max(np.linalg.norm(residual)*np.linalg.norm(direction),1e-300)),
        'scope':'empirical tangent-space diagnostic at theta=1; neither global reachability nor impossibility proof'}
