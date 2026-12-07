"""Shared response contract; no targets enter any trajectory construction."""
from pathlib import Path
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE/'state_learning'))
sys.path.insert(0,str(HERE/'linear_response'))
from trace import encode
from operator_response import encode_response

RIDGE=1e-4
MESH=10.


def response_feature(arm,params,raw,shared,times,tables,manifest,cached_real=None):
    calls=[];started=time.perf_counter()
    if arm=='ordinary_linear':
        result=encode_response(params,raw,times,tables,manifest)
        difference=result.pop('features');calls.append({'role':'single',**result})
    else:
        if cached_real is None:
            result=encode(arm,params,raw,times,tables,manifest,theta=1.,dtheta=0.)
            real=result.pop('features');result.pop('feature_tangent');calls.append({'role':'real',**result})
        else:real=cached_real[:,:,:24]
        null=raw.copy();null[:,:,[0,2]]=0.
        result=encode(arm,params,null,times,tables,manifest,theta=1.,dtheta=0.)
        reference=result.pop('features');result.pop('feature_tangent')
        calls.append({'role':'matched',**result});difference=real-reference
    return {'features':np.concatenate((difference,shared[:,:,:2]),axis=-1),'calls':calls,
        'cached_real_reused':arm!='ordinary_linear' and cached_real is not None,
        'seconds':time.perf_counter()-started,'target_accessed':False}


def predict(feature,weight,scale,output_scale):
    return (feature/scale)@weight*output_scale


def augmented(feature,target,scale,output_scale,metric):
    z=feature/scale;half=len(z)//2;design=z.reshape(-1,26)
    mesh=(z[:half]-z[half:]).reshape(-1,26)
    penalty=np.linalg.cholesky(metric).T
    a=np.vstack((design/np.sqrt(len(design)),np.sqrt(RIDGE)*penalty,np.sqrt(MESH/len(mesh))*mesh))
    y=(target/output_scale).reshape(-1,4)
    b=np.vstack((y/np.sqrt(len(y)),np.zeros((26+len(mesh),4))))
    return a,b


def score(feature,target,weight,scale,output_scale):
    value=predict(feature,weight,scale,output_scale);error=value-target
    mse=np.mean(error**2,axis=1);zero=np.mean(target**2,axis=1);bias=np.mean(error,axis=1)**2
    half=len(feature)//2
    mesh=np.mean(((value[:half]-value[half:])/output_scale)**2,axis=1)
    return {'prediction':value,'mse':mse,'zero_mse':zero,'nmse':mse/zero,'bias2':bias,
        'centered_mse':mse-bias,'mesh_nmse':mesh}
