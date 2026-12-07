"""Invertible TRAIN preconditioning with explicit regularizer transport controls."""
import numpy as np

RIDGE=1e-4
MESH=10.
METHODS=('original','transported','changed_metric')


def geometry(feature,center,scale):
    z=(feature-center)/scale
    flat=z.reshape(-1,28)
    covariance=flat.T@flat/len(flat)
    eigenvalues,vectors=np.linalg.eigh(covariance)
    if eigenvalues.min()<-1e-12 or np.any(eigenvalues+RIDGE<=0):
        raise ArithmeticError('TRAIN covariance failed its positive ridge geometry')
    transform=vectors/np.sqrt(eigenvalues+RIDGE)
    metric=covariance+RIDGE*np.eye(28)
    if not np.allclose(transform.T@metric@transform,np.eye(28),rtol=0,atol=1e-10):
        raise ArithmeticError('full-rank TRAIN whitening consistency failed')
    return transform,metric,eigenvalues


def predict(feature,weights,center,scale,output_scale):
    return (((feature-center)/scale)@weights[:-1]+weights[-1])*output_scale


def original_condition(feature,center,scale):
    z=(feature-center)/scale
    design=np.column_stack((z.reshape(-1,28),np.ones(z.shape[0]*z.shape[1])))
    mesh=np.column_stack(((z[:3]-z[3:]).reshape(-1,28),np.zeros(3*z.shape[1])))
    a=np.vstack((design/np.sqrt(len(design)),np.sqrt(RIDGE)*np.diag(np.r_[np.ones(28),0.]),
        np.sqrt(MESH/len(mesh))*mesh))
    return float(np.linalg.cond(a))


def objective(feature,target,weights,center,scale,output_scale,metric):
    z=(feature-center)/scale
    value=z@weights[:-1]+weights[-1]
    residual=value-target/output_scale
    difference=value[:3]-value[3:]
    penalty=float(np.sum(weights[:-1]*(metric@weights[:-1]))/4)
    return float(np.mean(residual**2)+RIDGE*penalty+MESH*np.mean(difference**2))


def fit(feature,target,center,scale,output_scale,transform,transport):
    z=(feature-center)/scale
    values=z@transform
    design=np.column_stack((values.reshape(-1,28),np.ones(values.shape[0]*values.shape[1])))
    mesh=np.column_stack(((values[:3]-values[3:]).reshape(-1,28),np.zeros(3*values.shape[1])))
    penalty=np.zeros((29,29));penalty[:28,:28]=transform if transport else np.eye(28)
    y=(target/output_scale).reshape(-1,4)
    a=np.vstack((design/np.sqrt(len(y)),np.sqrt(RIDGE)*penalty,np.sqrt(MESH/len(mesh))*mesh))
    b=np.vstack((y/np.sqrt(len(y)),np.zeros((29+len(mesh),4))))
    transformed=np.linalg.lstsq(a,b,rcond=None)[0]
    weights=np.vstack((transform@transformed[:-1],transformed[-1]))
    return weights,{'augmented_condition_number':float(np.linalg.cond(a)),
        'head_stationarity_max_absolute':float(abs(a.T@(a@transformed-b)).max()),
        'raw_feature_weight_norm':np.linalg.norm(weights[:-1]*output_scale/scale[:,None],axis=0).tolist(),
        'transported_original_penalty':transport,'fitted_coefficients':116}


def scores(feature,target,weights,center,scale,output_scale,transform):
    value=predict(feature,weights,center,scale,output_scale)
    error=value-target
    mse=np.mean(error**2,axis=1);bias2=np.mean(error,axis=1)**2
    variance=np.mean((error-error.mean(axis=1,keepdims=True))**2,axis=1)
    if np.max(abs(mse-bias2-variance))>1e-12:raise ArithmeticError('bias/variance identity failed')
    zero=np.mean(target**2,axis=1)
    count=len(feature)//2
    mesh=np.mean(((value[:count]-value[count:])/output_scale)**2,axis=1)
    leverage=np.sum((((feature-center)/scale)@transform)**2,axis=-1)
    return {'prediction':value,'mse':mse,'bias2':bias2,'centered_mse':variance,'zero_mse':zero,'nmse':mse/zero,
        'mesh_nmse':mesh,'leverage':leverage}
