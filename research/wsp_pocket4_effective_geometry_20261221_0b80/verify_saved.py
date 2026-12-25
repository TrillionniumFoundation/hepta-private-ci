"""Recompute exact support algebra from saved bytes; no device/model access."""
import base64
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import time

def load_adapter(raw):
    n = int.from_bytes(raw[:8], 'little')
    h = json.loads(raw[8:8+n])
    ans = {}
    for k, v in h.items():
        if k == '__metadata__':
            continue
        assert v['dtype'] == 'F32'
        a,b = v['data_offsets']
        values = [F(x[0]) for x in struct.iter_unpack('<f',raw[8+n+a:8+n+b])]
        r,c = v['shape']
        assert len(values) == r*c
        ans[k] = [values[i*c:(i+1)*c] for i in range(r)]
    return ans

def exact(record):
    return F(int(record['numerator']),int(record['denominator']))

def main():
    start, cpu = time.monotonic(), time.process_time()
    here = Path(__file__).resolve().parent
    rb = (here/'RESULT.private.json').read_bytes()
    r = json.loads(rb)
    child = (here.parent/'pocket4_adapter_current.safetensors').read_bytes()
    parent = base64.b64decode(r['parent_adapter_base64'],validate=True)
    assert hashlib.sha256(parent).hexdigest() == r['parent_adapter']['sha256']
    assert hashlib.sha256(child).hexdigest() == r['child_adapter']['sha256']
    a,b = load_adapter(child),load_adapter(parent)
    num = den = F(0)
    per = []
    for layer in r['layers']:
        module = 'model.'+layer['module']
        A,B = a[module+'.A'],a[module+'.B']
        C,D = b.get(module+'.A'),b.get(module+'.B')
        raw = base64.b64decode(layer['selected_base_f16_base64'],validate=True)
        w = [F(x[0]) for x in struct.iter_unpack('<e',raw)]
        n = F(0)
        d = F(int(layer['base_full_squared_integer_2pow48']),2**48)
        changed = 0
        for i in range(layer['support_rows']):
            for j in range(layer['support_cols']):
                new = sum((B[i][k]*A[k][j] for k in range(len(A))),F(0))
                old = F(0) if C is None else sum((D[i][k]*C[k][j] for k in range(len(C))),F(0))
                n += (new-old)**2
                d += 2*w[i*layer['support_cols']+j]*old + old**2
                changed += new != old
        assert n == exact(layer['exact_delta_squared'])
        assert d == exact(layer['exact_parent_squared'])
        assert changed == layer['real_changed_coordinates']
        assert (n/d <= F(1,200)**2) == layer['within_real_matrix_layer_limit']
        num += n;den += d
        per.append({'module':layer['module'],'exact_numerator_and_denominator_equal':True,'changed_coordinates':changed})
    assert num == exact(r['global_exact_delta_squared'])
    assert den == exact(r['global_exact_parent_squared'])
    assert (num/den <= F(1,400)**2) == r['within_real_matrix_global_limit']
    out = {'schema':'hepta.wsp.pocket4.saved_support_geometry_check.v1','result_file_sha256':hashlib.sha256(rb).hexdigest(),
           'layers':per,'passed':True,'model_forwards':0,'gradient_steps':0,'remote_reads':0,
           'scope':'Support algebra, adapter hashes, and rational budget comparisons independently reconstructed. Full base norm integers remain bound to original remote tensor reads, not duplicated here.',
           'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start}
    (here/'SAVED_ALGEBRA_CHECK.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(json.dumps(out,sort_keys=True))

if __name__ == '__main__':
    main()
