"""Compare the actual native first derivatives against rigorous rational intervals for the captured coordinate."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,sys,tarfile

def main(bundle,native_path,output):
    assert hashlib.sha256(bundle.read_bytes()).hexdigest()=='8d77a8944cd3896fcd99ba06a960c3b77f633d75006826d0901769f9bb7e9fa0'
    assert hashlib.sha256(native_path.read_bytes()).hexdigest()=='b42978e7130df7da38d62799a67157bf6589212c9f0c7e692675a7c6b0e9f9ee'
    with tarfile.open(bundle,'r:xz') as tar:
        truth=json.load(tar.extractfile('ACTUAL111_SCORE_TRANSPORT.json'))
    native=json.loads(native_path.read_bytes())
    order=('x','b','mu','sigma','dt','reset')
    pairs=[]
    for tag,key in [('log_hit_mass','actual_survivor_global_logscore'),('voltage','actual_quantile_transport')]:
        for name,interval in zip(order,truth[key],strict=True):
            pairs.append((tag+'/'+name,native['derivatives_hex'][tag][name],interval))
    pairs.append(('log_survival',native['values_hex']['log_hit_mass'],truth['logS']))
    pairs.append(('hit_probability',native['values_hex']['hit_probability'],truth['F']))
    result={}
    for name,machine,interval in pairs:
        native_value=F(float.fromhex(machine))
        low,high=F(interval['lower']),F(interval['upper'])
        assert low<=high
        error=max(abs(native_value-low),abs(native_value-high))
        bound=float(error)
        if F(bound)<error:
            bound=math.nextafter(bound,math.inf)
        result[name]={'machine_hex':machine,'absolute_error_upper':bound,'rational_error_upper':str(error)}
    output.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print({k:v['absolute_error_upper'] for k,v in result.items()})

if __name__=='__main__':
    main(*(Path(v) for v in sys.argv[1:]))
