"""Use the frozen multimedia kernel to measure finite-catalog information loss; post hoc."""
from collections import Counter, defaultdict
import hashlib
import importlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import numpy as np
import PIL

SHA = {'catalog':'663f2e2ceebb9b2493684cc4a121f103bbc38c980f8ce7e8f062489f30052295',
       'views':'3b151227965266f6f0c7d964f47d3de40f188347dbcd2d7aa9e9999fd92c43a9',
       'summary':'511bed3450afecd6a57487cf5ea8b35c57cf054cd6d513bf4ce6feff4a395350',
       'kernel':'6c607bd63b9e2194dd456b7fadce25e0a20e4f95252650491e3868a738b03a93',
       'codec':'fbf7c0b0561d6cd0c38e606f3475b40f526e629dc8a17e1e7a02e090c512ca33'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need(value, msg):
    if not value:
        raise ValueError(msg)


def checked(path, key):
    data=path.read_bytes(); need(sha(data)==SHA[key],key+' original changed'); return data


def target_bytes(values):
    out=[b'HEPTA-CATALOG-TYPED-v1\x00',struct.pack('>Q',len(values))]
    for name,a in sorted(values.items()):
        meta=json.dumps([name,a.dtype.str,list(a.shape)],separators=(',',':'),ensure_ascii=True).encode()
        data=np.ascontiguousarray(a).tobytes(order='C')
        for v in (meta,data): out.extend((struct.pack('>Q',len(v)),v))
    return b''.join(out)


def run(catalog,views_path,summary_path,kernel_path):
    c=json.loads(checked(catalog,'catalog')); prior=json.loads(checked(summary_path,'summary'))
    checked(views_path,'views'); checked(kernel_path,'kernel'); checked(kernel_path.with_name('observable_codec_v3.py'),'codec')
    spec=importlib.util.spec_from_file_location('catalog_views',views_path); view=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(view)
    # Isolate the two pinned research modules without executing mutable parent package initializers.
    import types
    parent=types.ModuleType('_frozen_catalog_kernel'); parent.__path__=[str(kernel_path.parent)]
    sys.modules[parent.__name__]=parent
    k=importlib.import_module('_frozen_catalog_kernel.joint_kernel_v4')
    codec=sys.modules['_frozen_catalog_kernel.observable_codec_v3']
    need(Path(k.__file__).resolve()==kernel_path.resolve() and
         Path(codec.__file__).resolve()==kernel_path.with_name('observable_codec_v3.py').resolve() and
         tuple(k.BANDWIDTHS)==(.1,.3,1.),'loaded sources differ')
    representatives={}; observations=[]; view_counts=defaultdict(lambda:defaultdict(Counter)); pairs=[]
    n=len(c['cases']); need(n==240,'population')
    for i,row in enumerate(c['cases']):
        loc=catalog.parent/f'CASE-{i:04d}'; raw=(loc/'PUBLIC.typed.bin').read_bytes()
        need(row['case_index']==i and sha(raw)==row['public_id'],'public identity')
        f=view.typed(raw); tok=f['tokens'][1]; bag=tuple(sorted(struct.unpack('<3q',tok)))
        def pick(names): return tuple(f[n] for n in sorted(names))
        keys={'full_typed_public':raw,'all_with_bag_of_tokens':(bag,pick(set(f)-{'tokens'})),
              'all_nontext':pick(set(f)-{'tokens'}),'ordered_text_only':pick({'tokens'}),
              'bag_of_tokens_only':bag,'three_sensor_masks_only':pick({'audio_mask','image_mask','video_mask'}),
              'audio_plus_its_mask':pick({'audio','audio_mask'}),'image_plus_its_mask':pick({'image','image_mask'}),
              'video_plus_its_mask':pick({'video','video_mask'}),'no_input':()}
        tid=row['target_typed_sha256']
        if tid not in representatives:
            need(sha((loc/'TARGET.npz').read_bytes())==row['target_file_sha256'],'npz bytes')
            with np.load(loc/'TARGET.npz',allow_pickle=False) as z: t={name:z[name].copy() for name in z.files}
            tb=target_bytes(t); need(tb==(loc/'TARGET.typed.bin').read_bytes() and sha(tb)==tid,'decoded actual target')
            representatives[tid]=len(observations); observations.append(t)
        for name,key in keys.items(): view_counts[name][key][representatives[tid]]+=1
        pairs.append(keys)
    D=len(observations); need(D==16,'target alphabet')
    K=np.array([[k.kernel(a,b) for b in observations] for a in observations],dtype=np.float64)
    need(np.array_equal(K,K.T) and np.array_equal(K.diagonal(),np.ones(D))
         and np.isfinite(K).all() and K.min()>=0 and K.max()<=1,'invalid measured matrix')
    def vector(ct):
        v=np.zeros(D,dtype=np.float64)
        for i,cnt in ct.items(): v[i]=cnt
        return v/v.sum()
    stats={}; laws={}; normalizers={}
    for name,groups in view_counts.items():
        need(view.metrics(groups,n)=={**prior['views'][name],'distinct_targets_per_class_histogram':
             {int(key):v for key,v in prior['views'][name]['distinct_targets_per_class_histogram'].items()}},'views differ '+name)
        laws[name]={key:vector(ct) for key,ct in groups.items()}
        moments=[]; modes=[]
        for key,ct in groups.items():
            v=laws[name][key]; m=K@v; weight=sum(ct.values())/n
            moments.append(weight*float(v@m)); modes.append(weight*float(m.max()))
        C=math.fsum(moments); best=math.fsum(modes); normalizers[name]=C
        stats[name]={'classes':len(groups),'within_view_posterior_kernel_mean_norm_squared':C,
                     'true_global_q_using_view_posterior':(5-C)/6,
                     'true_global_q_best_deterministic_output_restricted_to_16_target_records':1-best/3}
    full=normalizers['full_typed_public']; worst_resid=0.0
    for name in stats:
        direct=[]; best_direct=[]
        for keys in pairs:
            v=laws['full_typed_public'][keys['full_typed_public']]; w=laws[name][keys[name]]
            d=v-w; direct.append(float(d@(K@d)))
            idx=int(np.argmax(K@w)); delta=v.copy(); delta[idx]-=1
            best_direct.append(float(delta@(K@delta)))
        loss=math.fsum(direct)/n; detloss=math.fsum(best_direct)/n
        err=abs(loss-(full-normalizers[name])); err2=abs(detloss/6-(stats[name]['true_global_q_best_deterministic_output_restricted_to_16_target_records']-(5-full)/6))
        need(err<2e-12 and err2<2e-12 and min(direct)>-2e-12 and min(best_direct)>-2e-12,'decomposition failure')
        worst_resid=max(worst_resid,err,err2)
        stats[name].update({'mean_MMD2_full_vs_view_posterior_direct':loss,
                            'mean_MMD2_full_vs_best_deterministic_16_direct':detloss})
    return {'schema':'hepta.actual-finite-catalog-registered-kernel-bayes-reference.v1',
            'scope':'post-hoc population oracle, original task 00; no model predictions',
            'pins':SHA,'analysis_source_sha256':sha(Path(__file__).read_bytes()),
            'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'pillow':PIL.__version__},
            'cases':n,'distinct_target_records':D,'original_kernel_calls':D*D,
            'matrix_dtype':'little-endian float64 for byte identity','matrix_sha256':sha(K.astype('<f8').tobytes()),
            'maximum_decomposition_absolute_error':worst_resid,'views':stats,
            'private_targets_exposed_to_real_policy':False,'neural_calls':0,'random_draws':0,'optimizer_updates':0,
            'provider_submissions':0,'ordinary_vs_hepta_or_heldout_performance_claimed':False}


if __name__=='__main__':
    result=run(*(Path(x) for x in sys.argv[1:5])); data=json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n'
    with Path(sys.argv[5]).open('x',encoding='utf-8') as out: out.write(data)
    print(json.dumps({'result_bytes':len(data.encode()),'result_sha256':sha(data.encode()),
                      'original_kernel_calls':result['original_kernel_calls']}))
