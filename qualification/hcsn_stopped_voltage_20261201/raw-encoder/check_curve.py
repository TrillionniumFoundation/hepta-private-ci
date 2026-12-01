"""Check the actual torch-independent price LUT generator against independent adaptive quadrature."""
import ast, hashlib, json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.interpolate import CubicHermiteSpline
from scipy.special import ndtr
here=Path(__file__).resolve().parent
program=ast.parse((here/'encoder.py').read_text())
subset=[n for n in program.body if isinstance(n,ast.FunctionDef) and n.name in ('digest','physics') or isinstance(n,ast.Assign) and any(getattr(t,'id','')=='TABLE' for t in n.targets)]
name={'json':json,'hashlib':hashlib,'np':np}
exec(compile(ast.Module(body=subset,type_ignores=[]),'encoder-price-part.py','exec'),name)
raw=(here/'strict.json').read_bytes();spec=json.loads(raw);ph=name['physics'](raw)
equity=CubicHermiteSpline(spec['knots'],spec['equity'],spec['equity_slope']);credit=CubicHermiteSpline(spec['knots'],spec['credit'],spec['credit_slope'])
def hit(x):
    z=quad(lambda s:1/np.sqrt(.22**2+4*(.025*equity(s)+.018*credit(s))),0.,x,epsabs=1e-11,epsrel=1e-11,limit=100)[0]
    return ndtr(.25-z)+np.exp(.5*z)*ndtr(-.25-z)
grid=np.linspace(0,1.1,4097)
x=np.linspace(.1,.72,321)
pr=np.array([hit(v) for v in x]);h,inv,lo,base=ph['native']
native=np.interp(x,grid,h);constant=np.interp(x,grid,ph['constant'][0]);pros=np.linspace(lo,1.,len(inv))
wall=1.38*base/(1+np.interp(native,pros,inv));recovered=np.interp(1.38*base/wall-1,grid,h)
report=dict(source_file_sha=hashlib.sha256((here/'encoder.py').read_bytes()).hexdigest(),table_sha=hashlib.sha256(raw).hexdigest(),points=len(x),interval=[float(x[0]),float(x[-1])],adaptive_quadrature_max_abs=float(np.max(abs(native-pr))),physical_wire_max_abs=float(np.max(abs(recovered-native))),wall_range=[float(wall.min()),float(wall.max())],constant_center_diff=float(np.interp(.38,grid,h)-np.interp(.38,grid,ph['constant'][0])),constant_vs_native_max_abs=float(np.max(abs(native-constant))),no_fit_or_held_data=True)
assert report['adaptive_quadrature_max_abs']<2e-6 and report['physical_wire_max_abs']<2e-6 and report['wall_range'][0]>0 and abs(report['constant_center_diff'])<2e-6 and report['constant_vs_native_max_abs']>1e-4
(here/'curve-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
