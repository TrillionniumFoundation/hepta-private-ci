"""Independent stdlib check of the isolated CPU flow receipt and every saved row."""
import base64
import hashlib
import io
import json
import lzma
from pathlib import Path
import sys

import build

sys.path.insert(0,str(build.HERE.parent/'cell_review_independent_20261229'))
if build.digest((Path(sys.path[0])/'check.py').read_bytes()) != 'd5271e3071bb76c12a6aa3f8a9a5e12877f279a9071ec9c4e281fc7a88d5bc43':
    raise ValueError('independent verifier pin')
import check as independent

J = range(4)
certify = independent.certify
require = independent.require
digest = independent.digest
doc = independent.doc
flat = independent.flat
math = independent.math


def unpack(obj,expected):
    run = obj['run']
    r = obj['report']
    require(run['exit_code']==0 and run['pack_sha256']==expected and 0<run['seconds']<125 and
            r['schema']=='hepta.hcsn.condition.flow.1' and r['ok'] is True and not r['gates'],'run')
    require(r['cpu_threads']==1 and r['limit_as']==2**31 and 0<r['rss_kib']<2**21 and
            r['training_steps']==r['updates']==0 and r['cuda_initialized'] is False,'scope')
    freeze = build.DOC/'FREEZE.json'
    require(r['input_freeze']==digest(freeze.read_bytes()),'freeze')
    profile = doc(build.DOC/'PRE_RUN.json')
    require(r['rows']==profile['rows'] and len(r['rows'])==18 and sum(r['rows'].values())==2769,'rows')
    packed = base64.b85decode(obj['arrays_b85'])
    require(len(packed)==r['xz_bytes'] and digest(packed)==r['xz_sha256'],'packed arrays')
    dec = lzma.LZMADecompressor(memlimit=2**27)
    b = dec.decompress(packed,max_length=2**22)
    require(dec.eof and not dec.unused_data and len(b)==r['bytes'] and digest(b)==r['sha256'],'unpacked arrays')
    saved = independent.arrays(io.BytesIO(b))
    require(len(saved)==r['arrays']==126,'array cardinality')
    return r,saved


def assignments(d):
    q = d['q']
    observed = q['contexts'][24:]
    yield 'cold',q['contexts'],q['conditional_q']
    for name in ('warm','slsqp','late_only','raw','refined'):
        source = d['scores'] if name=='refined' else q
        contexts = q['contexts'] if name in ('raw','late_only') else observed
        yield name,contexts*4,tuple(row for seed in source[name+'_q'] for row in seed)
    for k in (12,24):
        for m,name in enumerate(independent.METHODS+('raw','refined')):
            rows = []
            for s in J:
                for i in range(37):
                    ref = independent.policies(d,s,i)[m] if m<4 else d['scores'][name+'_q'][s][i]
                    rows.append(independent.quantize(ref,k))
            yield f'{name}_{k}',observed*4,tuple(rows)


def gradients(k,c,q,t,z,limits):
    ends = (independent.sym(0,0),((1.,0.,0.,0.),)+independent.sym(0,0)[1:],independent.sym(0,1),
            ((.1,)*4,)+tuple(tuple(.6 if i==(j+1)%4 else 0 for i in J) for j in J))
    errors = {}
    expected = independent.evaluate(c,q)
    for j,end in enumerate(ends):
        direction = z[k+'_directions'][j]
        require(tuple(flat(direction))==tuple(x-y for x,y in zip(flat(end),flat(q),strict=True)), 'endpoint')
        prod = math.fsum(x*y for x,y in zip(flat(direction),flat(expected['gradient']),strict=True))
        autograd = z[k+'_directional_autograd'][j]
        fd = z[k+'_directional_fd'][j]
        certify(errors,'product',prod,autograd,limits['full_gradient_error'])
        certify(errors,'actual_fd',autograd,fd,limits['directional_finite_difference_error'])
        def point(scale):
            policy = tuple(tuple(x+scale*dx for x,dx in zip(row,delta)) for row,delta in zip(q,direction))
            return independent.evaluate(c,policy)['value']
        v1,v2 = point(2e-5),point(4e-5)
        slope = (-3*expected['value']+4*v1-v2)/4e-5
        certify(errors,'independent_fd',prod,slope,limits['directional_finite_difference_error'])
    require(t['directions']==4 and t['full_gradient_error']<limits['full_gradient_error'] and
            errors['actual_fd']==t['directional_finite_difference_error'],'historical procedure')
    return errors


def verify(r,z,d):
    thresholds = d['protocols'][2]['thresholds']
    limits = dict(early=thresholds['output_error'],final=thresholds['output_error'],value=thresholds['value_error'],
                  late_value=thresholds['value_error'],z=thresholds['z_error'],gradient=thresholds['full_gradient_error'])
    checks = {}
    row_errors = {}
    derivative_errors = {}
    paired = {}
    for name,contexts,policies in assignments(d):
        n = r['rows'][name]
        a = {k:z[name+'_'+k] for k in limits}
        require(all(len(x)==n for x in a.values()) and n==len(contexts)==len(policies), 'all rows')
        t = r['metrics'][name]
        require(max(t['flow'].values())<2e-13 and all(0<=t[k]<b for k,b in limits.items()),'original limits')
        errors = {}
        for i,(c,q) in enumerate(zip(contexts,policies,strict=True)):
            observed = a['early'][i],a['final'][i]
            actual = independent.evaluate(c,q,observed=observed)
            analytic = independent.evaluate(c,q)
            for k,ref in [('early','y0'),('final','y1'),('value','value'),('z','z'),('late_value','u1'),
                          ('gradient','gradient')]:
                certify(errors,k,a[k][i],analytic[ref],limits[k])
                if k not in ('early','final','gradient'):
                    certify(errors,'from_saved_'+k,a[k][i],actual[ref],limits[k])
            if name in ('raw','refined'):
                s,j = divmod(i,61 if name=='raw' else 37)
                j -= 24 if name=='raw' else 0
                if j>=0:
                    for k in ('early','final','value','z'):
                        old = d['physical'][name+'_actual_'+k][37*s+j]
                        certify(errors,'historic_'+k,a[k][i],old,limits[k])
        if name.endswith(('_12','_24')):
            method,size = name.rsplit('_',1)
            m,h = (independent.METHODS+('raw','refined')).index(method),(12,24).index(int(size))
            if m<4:
                target = [d['grid']['value'][s][i][h][m] for s in J for i in range(37)]
            else:
                target = [d['scores']['integer_value'][s][i][h][m-4] for s in J for i in range(37)]
            certify(errors,'frozen_integer',a['value'],target,limits['value'])
            paired[name] = [a['value'][s*37+i] for s in J for i in range(36)]
        else:
            ix = 60 if name in ('cold','late_only','raw') else 36
            derivative_errors[name] = gradients(name,contexts[ix],policies[ix],t['directions'],z,thresholds)
        for k,v in errors.items():
            if k in ('early','final','historic_early','historic_final','historic_z','historic_value','frozen_integer'):
                require(abs(v-t[k])<5e-15,'reported error')
            row_errors[k] = max(row_errors.get(k,0),v)
        checks[name] = errors
    differences = {}
    for k in ('12','24'):
        cold = paired['cold_'+k]
        refined = paired['refined_'+k]
        require(cold==paired['warm_'+k]==paired['slsqp_'+k],'same physical quantized values')
        delta = [r-c for c,r in zip(cold,refined)]
        differences[k] = dict(improved=sum(x<-3e-11 for x in delta),worse=sum(x>3e-11 for x in delta),
                              tied=sum(abs(x)<=3e-11 for x in delta),mean_loss_change=math.fsum(delta)/len(delta))
    return dict(checked_groups=len(checks), checked_rows=2769,continuous=993,integer=1776,gradient_coordinates=55380,
                independent_gradient_directions=24, max_abs_error=row_errors, group_max_abs_error=checks,
                known_directions=derivative_errors, quantized_physical_loss_changes_vs_refined=differences,
                torch_reexecuted_in_review=False, new_contexts=0, training_steps=0)


def run(path,*roots):
    b = path.read_bytes()
    obj = json.loads(b)
    spec = doc(build.DOC/'TRANSPORT.json')
    r,z = unpack(obj,spec['zip_sha256'])
    d = independent.inputs(*roots)
    report = verify(r,z,d)
    return dict(receipt_sha256=digest(b),arrays_sha256=r['sha256'],review=report)


if __name__=='__main__':
    require(len(sys.argv)==5,'review.py RECEIPT COMPARISON_ROOT ORIGINAL_ROOT PHYSICAL_ROOT')
    print(json.dumps(run(Path(sys.argv[1]),*map(Path,sys.argv[2:])),indent=2,sort_keys=True,allow_nan=False))
