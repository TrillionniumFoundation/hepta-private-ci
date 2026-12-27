"""One-dimensional upper relaxation. Epsilon given in millionths."""
import json
import sys
import law
from adversary import main

if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    grid=[list(map(int,s.split(','))) for s in sys.argv[2:]]
    print(json.dumps(main(law.load(sys.argv[1]),grid,'thin'),indent=2,allow_nan=False))
