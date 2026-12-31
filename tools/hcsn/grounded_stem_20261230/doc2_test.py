from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from doc2_source import summarize
domains=['dmv','one','two','three']
def make(i):
    group=(('customer','A'),('agent','Any questions?'),('customer','Thanks'),('agent',str(i)))
    return (domains[i%4],str(i%17) if i<3600 else 'novel',str(i),group)
print(json.dumps(summarize([make(i) for i in range(3474)],[make(i) for i in range(3474,4135)]),sort_keys=True))
