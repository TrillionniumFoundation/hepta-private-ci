"""Reduce display-only duplicates. Keep the SHA of the full reconstruction."""
import json,sys,hashlib
from pathlib import Path
def compact(raw):
    x=json.loads(raw)
    owners={'fine':'g4','g2':'g4','g3':'g4','fold1':'fold4','fold2':'fold4',
            'fold3':'fold4','foldfine':'pulse'}
    for k,ref in owners.items():
        if x['hashes'][k]!=x['hashes'][ref]:raise ValueError('unexpected arm change')
    branches={k:v for k,v in x['branches'].items()if k not in owners}
    return dict(full=hashlib.sha256(raw).hexdigest(),program=x['program'],
                predicted_bytes_matched=x['hashes'],reference=x['structural_reference'],
                same_output_hash=owners,selected_branches=branches,paired=x['paired'])
if __name__=='__main__':
    print(json.dumps(compact(Path(sys.argv[1]).read_bytes()),sort_keys=True,indent=2))
