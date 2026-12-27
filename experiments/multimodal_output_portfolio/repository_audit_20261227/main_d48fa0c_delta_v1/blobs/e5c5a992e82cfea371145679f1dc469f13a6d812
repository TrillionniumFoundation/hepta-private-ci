"""Synthetic scalar IEEE examples; not model, GPU, or GEMM execution."""
import argparse, hashlib, json, math, struct, time
from pathlib import Path

def f32(number):
    try: return struct.unpack('<f', struct.pack('<f', number))[0]
    except OverflowError: return math.copysign(math.inf, number)

def value(word): return struct.unpack('<f', struct.pack('<I', word))[0]
def word(number): return format(struct.unpack('<I', struct.pack('<f', number))[0], '08x')

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args(); cpu=time.process_time(); wall=time.monotonic()
    A=value(0x7f7fffff); x=2.0; B=0.0
    inner=f32(A*x); outer=f32(B*inner)
    assert math.isfinite(A) and math.isfinite(x) and A*B==0
    assert word(inner)=='7f800000' and math.isnan(outer)
    assert word(f32(value(0x80000000)+0.0))=='00000000'
    assert math.isnan(f32(0.0*float('inf')))
    result={'schema':'hepta.wsp.zero-adapter-scalar-boundary.v1','passed':True,
      'synthetic_scalar_cases':3,
      'cases':['finite A=maxF32,x=2,B=0: real BA=0, F32 inner=Inf and outer=NaN',
               'negative zero base plus positive zero delta changes output word',
               'zero A does not protect a nonfinite hidden input'],
      'actual_Laya_failure_claim':False,'general_GEMM_emulation_claim':False,
      'new_model_calls':0,'new_native_calls':0,'Torch_imports':0,'GPU_calls':0,
      'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
      'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}
    with args.out.open('x') as stream:
        json.dump(result,stream,indent=2,sort_keys=True);stream.write('\n')
    print(json.dumps({'passed':True,'scalar_cases':3,'CPU_seconds':result['CPU_seconds']}))

if __name__=='__main__': main()
