"""Deterministic direct assignment of finite labels. No task examples."""
import sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import model
from controls import tier
if __name__=='__main__':
    a=model.compile_plane(tier.oracle())
    sys.stdout.write(model.encode(a))
