from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from world_bind import WEIGHTS,build
if __name__=='__main__':sys.stdout.buffer.write(build(WEIGHTS))
