"""Differentiate the same augmented ridge/mesh optimum using QR solves."""
import numpy as np

from readout_credit import RIDGE,MESH_PENALTY,matrices


def geometry(feature,tangent,target,weights,center,scale,output_scale):
    design,derivative,mesh,mesh_derivative=matrices(feature,tangent,center,scale)
    y=(target/output_scale).reshape(-1,4)
    penalty=np.diag(np.r_[np.ones(28),0.])
    a=np.vstack((design/np.sqrt(len(y)),np.sqrt(RIDGE)*penalty,
        np.sqrt(MESH_PENALTY/len(mesh))*mesh))
    da=np.vstack((derivative/np.sqrt(len(y)),np.zeros_like(penalty),
        np.sqrt(MESH_PENALTY/len(mesh))*mesh_derivative))
    b=np.vstack((y/np.sqrt(len(y)),np.zeros((29+len(mesh),4))))
    residual=a@weights-b
    right=-(da.T@residual+a.T@(da@weights))
    _,upper=np.linalg.qr(a,mode='reduced')
    dweights=np.linalg.solve(upper,np.linalg.solve(upper.T,right))
    dr=da@weights+a@dweights
    gradient=float(2*np.sum(residual*(da@weights))/4)
    complete=float(2*np.sum(residual*dr)/4)
    residual_solve=a.T@(a@dweights)-right
    return {'profiled_gn_curvature':float(2*np.sum(dr*dr)/4),
        'gradient_same_augmented_objective':gradient,'gradient_with_head_derivative':complete,
        'gradient_cancellation_error':abs(gradient-complete),
        'augmented_loss':float(np.sum(residual**2)/4),
        'augmented_design_condition_number':float(np.linalg.cond(upper)),
        'head_stationarity_max_absolute':float(abs(a.T@residual).max()),
        'derivative_linear_solve_relative_residual':float(np.linalg.norm(residual_solve)/max(np.linalg.norm(right),1e-300)),
        'head_derivative_norm':float(np.linalg.norm(dweights)),
        'method':'two triangular QR-factor solves; no explicit inverse',
        'scope':'profiled Gauss-Newton approximation; fixed-budget actual-objective line search decides descent'}
