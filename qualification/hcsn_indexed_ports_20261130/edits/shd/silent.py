"""Benchmark exact silent-span powers of the Hepta decoder and exact LIF leak on identical event times."""
import argparse
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
from time import perf_counter
import numpy as np

D=ctypes.POINTER(ctypes.c_double);U=ctypes.POINTER(ctypes.c_uint16);I=ctypes.POINTER(ctypes.c_int64)


def ptr(x,t=D):return x.ctypes.data_as(t)
def cf(a):return np.ascontiguousarray(a,dtype=np.float64)


def joint(p,q):
    K,U,DK,DU=p;L,V,DL,DV=q
    return K@L,U+K@V,DK@L+K@DL,DU+DK@V+K@DV


def controlled(table,z):
    zz=32*(1+np.tanh(z));ix=min(int(zz),63)
    return table[ix]+(zz-ix)*(table[ix+1]-table[ix]),32*(1-np.tanh(z)**2)*(table[ix+1]-table[ix])


def silent_calculus(d,mix):
    F=d['obs'];T=d['kernel'];x0=-d['input_mu']/d['input_sd'];z=x0@mix[7,:20]+mix[7,20]
    K,dk=controlled(T,z);P=(K,K@F,dk,dk@F)
    identity=(np.eye(6),np.zeros((6,3)),np.zeros((6,6)),np.zeros((6,3)))
    out={}
    for length in (1,3,17,399):
        v=identity
        for i in range(length):v=joint(v,P)
        reduced=identity;size=length;a=P
        while size:
            if size&1:reduced=joint(reduced,a)
            a=joint(a,a);size>>=1
        def fd_at(x):
            k,_=controlled(T,x);b=np.eye(6);u=np.zeros((6,3))
            for j in range(length):b=b@k;u+=b@F
            return b,u
        e=1e-5;plus=fd_at(z+e);minus=fd_at(z-e)
        fd=[(a-b)/(2*e) for a,b in zip(plus,minus)]
        out[length]={'value_and_gradient_binary_vs_sequential_max':max(float(np.max(abs(x-y))) for x,y in zip(v,reduced)),
                     'state_derivative_fd_abs_max':float(np.max(abs(fd[0]-reduced[2]))),
                     'price_sum_derivative_fd_abs_max':float(np.max(abs(fd[1]-reduced[3])))}
        assert out[length]['value_and_gradient_binary_vs_sequential_max']<2e-10
        assert np.allclose(fd[0],reduced[2],atol=3e-8,rtol=1e-5) and np.allclose(fd[1],reduced[3],atol=3e-6,rtol=1e-5)
    lo=np.eye(6)[2].copy();up=lo.copy();first=None;signals=[]
    # A positive continuous receiving wall is driven by the lower price port; the log wall determines its local shock.
    for _ in range(30):
        lo=lo@K;port=float(lo@F[:,1]);delta=.02*(2*port-1);signals.append(delta)
        upper,_=controlled(T,delta/.02)
        if first is None:first=upper.copy()
        up=up@upper
    naive=np.eye(6)[2]@np.linalg.matrix_power(first,30)
    return out,{'steps':30,'log_receiver_wall_shift_min_max':[min(signals),max(signals)],
                'final_occupancy_if_lower_message_updates':up.tolist(),'final_if_first_driven_wall_held':naive.tolist(),
                'state_l1_discrepancy':float(np.abs(up-naive).sum())}


def main(q):
    lib=ctypes.CDLL(str(q.library));lib.build.restype=ctypes.c_void_p;lib.build.argtypes=[D,D,D,D,D,ctypes.c_int,ctypes.c_int,ctypes.c_int]
    lib.evaluate.argtypes=[ctypes.c_void_p,U,ctypes.c_int,ctypes.c_int,D,D,I];lib.evaluate.restype=None
    lib.destroy.argtypes=[ctypes.c_void_p];lib.destroy.restype=None
    data=np.load(q.capsule);trained=np.load(q.learned)
    band=trained.copy();r,c=np.indices((20,20));band[:,:20][abs(r-c)>2]=0
    modes={'identity':data['mix'],'learned':trained,'local_radius_2':band};rows={};proof,deep=silent_calculus(data,trained)
    inputs=[cf(data[n]) for n in ('kernel','obs')];center=cf(data['input_mu']);scale=cf(data['input_sd'])
    p_mu,p_sd,p_w,p_b=[data[n] for n in ('mu','sd','w','b')]
    for T in (48,240,1200,2400):
        source=np.ascontiguousarray(data[str(T)],dtype=np.uint16);n=len(source);outshape=(n,6,20,3)
        for family in ('hepta','lif'):
            for name,rawmix in modes.items():
                mix=cf(rawmix);key=f'{T}/{family}/{name}';rr={};hs=[];arrays=[];times=[[],[]];cold=[]
                for skip in (0,1):
                    t=perf_counter();h=lib.build(ptr(inputs[0]),ptr(inputs[1]),ptr(mix),ptr(center),ptr(scale),T,int(family=='lif'),skip)
                    setup=perf_counter()-t
                    output=np.empty(outshape);state=np.empty((n,20,6));metrics=np.empty(5,dtype='i8');hs.append(h);arrays.append((output,state,metrics))
                    t=perf_counter();lib.evaluate(h,ptr(source,U),n,T,ptr(output),ptr(state),ptr(metrics,I));cold.append([setup,perf_counter()-t])
                check=max(float(np.max(abs(x-y))) for x,y in zip(arrays[0][:2],arrays[1][:2]));assert check<2e-10
                must=0
                if family=='hepta':
                    pred=[(((t[0].reshape(n,360)-p_mu)/p_sd)@p_w+p_b).argmax(1) for t in arrays]
                    must=int(np.sum(pred[0]!=pred[1]));assert not must
                repeats=max(2,min(30,1000//T+2))
                for j in range(9):
                    for skip in (j%2,1-j%2):
                        h=hs[skip];out,final,met=arrays[skip];t=perf_counter()
                        for k in range(repeats):lib.evaluate(h,ptr(source,U),n,T,ptr(out),ptr(final),ptr(met,I))
                        times[skip].append((perf_counter()-t)/repeats)
                for skip,h in enumerate(hs):
                    mm=arrays[skip][2].tolist();lib.destroy(h)
                    rr['jump' if skip else 'tick']={'median_seconds':float(np.median(times[skip])),'trial_seconds':times[skip],'setup_seconds':cold[skip][0],
                        'cold_first_seconds':sum(cold[skip]),'bins_across_all_bands':mm[0],'zero_bins':mm[1],'skipped_runs':mm[2],'binary_or_lif_applications':mm[3],
                        'single_ticks_evaluated':mm[4],'metric_median_samples':9,'iterations_per_sample':repeats}
                rr['speedup_tick_over_jump']=rr['tick']['median_seconds']/rr['jump']['median_seconds']
                rr['max_output_or_state_error']=check;rr['ridge_decision_differences']=must if family=='hepta' else None
                rr['nonzero_mixer_coefficients']=int(np.count_nonzero(mix[:,:20]));rows[key]=rr
    ans={'rows':rows,'power_derivatives':proof,'evolving_receiving_wall':deep,'affinity':sorted(os.sched_getaffinity(0)),
         'data_sha256':hashlib.sha256(q.capsule.read_bytes()).hexdigest(),'model_sha256':hashlib.sha256(q.learned.read_bytes()).hexdigest()}
    q.out.write_text(json.dumps(ans,indent=2)+'\n')
    for k,v in rows.items():
        if k.startswith(('48/','2400/')):print(k,round(v['speedup_tick_over_jump'],3),flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('capsule',type=Path);a.add_argument('learned',type=Path);a.add_argument('library',type=Path);a.add_argument('out',type=Path);main(a.parse_args())
