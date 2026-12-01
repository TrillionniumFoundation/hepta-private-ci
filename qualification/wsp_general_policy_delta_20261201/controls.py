"""Small semantic and malformed-input controls for the offline native kernel."""
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

HERE=Path(__file__).parent


def node(tick,mask,old,terminal,edges):
    return {'tick':tick,'mask':mask,'old':old,'terminal':terminal,'edges':edges}


def encode(nodes,new):
    out=bytearray(b'HGDPv001'+struct.pack('<IIII',1,1,len(nodes),0))
    for s in nodes:
        out+=struct.pack('<II',s['tick'],s['mask'])
        out+=struct.pack('<6d',*s['old'])+struct.pack('<6d',*s['terminal'])
        for row in s['edges']:
            out+=struct.pack('<I',len(row))
            for p,j,fee in row: out+=struct.pack('<dId',p,j,fee)
    for score in new: out+=struct.pack('<6d',*score)
    return bytes(out)


def root_band(output,n):
    return struct.unpack_from('<2d',output,24+16*n+1+6*8)


def main(binary,folder):
    folder.mkdir(exist_ok=False)
    stop=[1.,0.,0.,0.,0.,0.]
    right=[0.,0.,0.,0.,0.,1.]
    cont=[0.,1.,0.,0.,0.,0.]
    mass=1-2**-30
    nodes=[node(0,51,stop,[0.]*6,[[(mass,1,.25)],[],[]]),
           node(1,49,stop,[0.,0.,0.,0.,-1.,1.],[[],[],[]])]
    good=encode(nodes,[cont,right])
    records=[]
    def invoke(name,raw):
        a,b=folder/(name+'.input.bin'),folder/(name+'.output.bin')
        a.write_bytes(raw)
        result=subprocess.run([str(binary),str(a),str(b)],capture_output=True,text=True)
        record={'name':name,'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr,
                'input_sha256':hashlib.sha256(raw).hexdigest(),'output_exists':b.exists()}
        records.append(record)
        return result,b,record
    result,path,record=invoke('negative_local_advantage_compensated',good)
    assert result.returncode==0
    lo,hi=root_band(path.read_bytes(),2)
    exact=F(mass)*(F(1)-F(.25))
    wrong_cost_outside=F(mass)-F(.25)
    assert F(lo)<=exact<=F(hi) and lo>0 and not F(lo)<=wrong_cost_outside<=F(hi)
    record.update({'root_native_interval':[lo,hi],'exact_gain':[str(exact.numerator),str(exact.denominator)],
                   'one_step_advantage_display':float(-F(mass)*F(.25)),
                   'wrong_fee_outside_weighted_row_excluded':True})
    tied=[node(0,55,cont,[0.]*6,[[(1.,1,.03)],[(1.,2,.03)],[]]),
          node(1,49,right,[0.,0.,0.,0.,-.1,.1],[[],[],[]]),
          node(1,49,right,[0.,0.,0.,0.,-.1,.1],[[],[],[]])]
    result,path,record=invoke('zero_true_gain_interval_unresolved',encode(tied,[[0.,0.,1.,0.,0.,0.],right,right]))
    assert result.returncode==0
    lo,hi=root_band(path.read_bytes(),3)
    assert lo<0<hi and '"all_state_noninferior":false' in result.stdout
    record.update({'exact_gain':["0","1"],'root_native_interval':[lo,hi],'not_clamped_into_acceptance':True})
    bad=[]
    x=deepcopy(nodes);x[0]['edges'][0][0]=(0.,1,.25);bad.append(('zero_active_row_mass',encode(x,[cont,right])))
    x=deepcopy(nodes);x[0]['edges'][0][0]=(mass,0,.25);bad.append(('cycle',encode(x,[cont,right])))
    x=deepcopy(nodes);x[0]['edges'][0][0]=(-.1,1,.25);bad.append(('negative_mass',encode(x,[cont,right])))
    x=deepcopy(nodes);x[0]['edges'][0][0]=(mass,1,-.25);bad.append(('negative_fee',encode(x,[cont,right])))
    x=deepcopy(nodes);x[0]['old'][2]=float('nan');bad.append(('nonfinite_score',encode(x,[cont,right])))
    x=deepcopy(nodes);x[0]['mask']=50;bad.append(('stop_mask_absent',encode(x,[cont,right])))
    bad.extend([('truncated',good[:-1]),('trailing',good+b'x'),('count_budget',b'HGDPv001'+struct.pack('<II',257,1))])
    for name,raw in bad:
        result,path,record=invoke(name,raw)
        assert result.returncode==2 and not path.exists()
    preserved=folder/'preexisting.output.bin';preserved.write_bytes(b'PRESERVE_ORIGINAL_BYTES')
    result=subprocess.run([str(binary),str(folder/'negative_local_advantage_compensated.input.bin'),str(preserved)],capture_output=True,text=True)
    assert result.returncode==2 and preserved.read_bytes()==b'PRESERVE_ORIGINAL_BYTES'
    records.append({'name':'preexisting_output_preserved','returncode':result.returncode,'stderr':result.stderr,'original_bytes_unchanged':True})
    c_source=folder/'fp_modes.c'
    c_source.write_text('''#include <xmmintrin.h>
#include <stdlib.h>
__attribute__((constructor)) static void set_test_fp_mode(void) {
    const char *setting = getenv("HEPTA_CONTROL_MXCSR");
    if (setting) _mm_setcsr(_mm_getcsr() | (unsigned)strtoul(setting, 0, 16));
}
''')
    lib=folder/'fp_modes.so'
    built=subprocess.run(['cc','-shared','-fPIC','-O2',str(c_source),'-o',str(lib)],capture_output=True,text=True)
    assert built.returncode==0,(built.stdout,built.stderr)
    for name,bits in [('ftz','8000'),('daz','40'),('ftz_and_daz','8040')]:
        env=os.environ.copy();env['LD_PRELOAD']=str(lib);env['HEPTA_CONTROL_MXCSR']=bits
        output=folder/(name+'.output.bin')
        result=subprocess.run([str(binary),str(folder/'negative_local_advantage_compensated.input.bin'),str(output)],env=env,capture_output=True,text=True)
        assert result.returncode==2 and 'gradual underflow required' in result.stderr and not output.exists()
        records.append({'name':name+'_refused','returncode':result.returncode,'stderr':result.stderr,'output_exists':False})
    report={'schema':'hepta.general-policy-delta.controls.v1','status':'PASS','controls':records,
            'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'binary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),
            'scientific_worlds_reexecuted':0,'new_model_forwards':0,'production_adoption':False}
    with (HERE/'CONTROLS.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps({'status':'PASS','controls':len(records)}))


if __name__=='__main__':main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
