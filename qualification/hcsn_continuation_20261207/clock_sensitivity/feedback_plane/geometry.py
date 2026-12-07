"""Complete two-axis implicit readout derivatives and per-world profile losses."""
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE/'response_alignment'))
from feature_contract import augmented,MESH

LABELS=('train_linear','train_nonlinear','validation_linear','validation_nonlinear','train_augmented')


def world_losses(feature,target,weight,scale,output_scale):
    prediction=(feature/scale)@weight*output_scale
    nmse=np.mean((prediction-target)**2,axis=1)/np.mean(target**2,axis=1)
    return np.asarray([nmse[:,:2].mean(),nmse[:,2:].mean()])


def world_gradient(feature,eligibility,target,weight,wp,scale,output_scale):
    prediction=(feature/scale)@weight*output_scale
    derivative=((eligibility/scale)@weight+(feature/scale)@wp)*output_scale
    gradient=2*np.mean((prediction-target)*derivative,axis=1)/np.mean(target**2,axis=1)
    return np.asarray([gradient[:,:2].mean(),gradient[:,2:].mean()])


def profile(features,eligibilities,targets,weight,scale,output_scale,metric):
    a,b=augmented(features['train'],targets['train'],scale,output_scale,metric)
    residual=a@weight-b;_,r=np.linalg.qr(a,mode='reduced')
    directions=[];derivatives=[];metrics=[]
    for axis in range(2):
        e=eligibilities['train'][axis]/scale;half=len(e)//2;n=e.shape[0]*e.shape[1]
        ap=np.vstack((e.reshape(-1,26)/np.sqrt(n),np.zeros((26,26)),
            np.sqrt(MESH/(half*e.shape[1]))*(e[:half]-e[half:]).reshape(-1,26)))
        rhs=-ap.T@residual-a.T@ap@weight
        wp=np.linalg.solve(r,np.linalg.solve(r.T,rhs));rp=ap@weight+a@wp
        gradient=float(2*np.sum(residual*(ap@weight))/4)
        solve=float(np.linalg.norm(a.T@a@wp-rhs)/max(np.linalg.norm(rhs),1e-300))
        cancellation=abs(gradient-float(2*np.sum(residual*rp)/4))
        if solve>1e-8 or cancellation>1e-8:raise ArithmeticError('implicit derivative failed')
        values=[]
        for phase in ('train','validation'):
            values.extend(world_gradient(features[phase],eligibilities[phase][axis],targets[phase],weight,wp,scale,output_scale))
        values.append(gradient);directions.append(values);derivatives.append(wp)
        metrics.append({'axis':axis,'solve_relative_residual':solve,'envelope_cancellation_error':cancellation,
            'profiled_gn_curvature':float(2*np.sum(rp*rp)/4)})
    return np.asarray(directions).T,np.asarray(derivatives),{'axes':metrics,
        'stationarity':float(abs(a.T@residual).max()),'augmented_condition_number':float(np.linalg.cond(a)),
        'base_augmented_objective':float(np.sum(residual**2)/4),'qr_factorizations':1,'implicit_head_solves':2}


def losses(features,targets,weight,scale,output_scale,metric):
    result=[]
    for phase in ('train','validation'):result.extend(world_losses(features[phase],targets[phase],weight,scale,output_scale))
    a,b=augmented(features['train'],targets['train'],scale,output_scale,metric)
    result.append(float(np.sum((a@weight-b)**2)/4))
    return np.asarray(result)
