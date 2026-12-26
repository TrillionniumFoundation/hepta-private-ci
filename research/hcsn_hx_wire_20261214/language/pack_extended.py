"""Build the second controlled GPU comparison without changing the first script."""
from pathlib import Path
import subprocess,sys
here=Path(__file__).resolve().parent
data=subprocess.check_output([sys.executable,"-B",str(here/"pack.py")],text=True)
code=(here.parent/"debt_put/solution.py").read_text().replace("sys.path.insert(0,str(Path(__file__).resolve().parents[1]))","")
start,end=data.split('if __name__=="__main__":')
print(start)
print("mod=sys.modules['solution']=types.ModuleType('solution')")
print("exec(compile("+repr(code)+", 'solution', 'exec'),mod.__dict__)")
print((here/"extend.py").read_text())
print('if __name__=="__main__":'+end)
