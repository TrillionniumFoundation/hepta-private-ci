"""Package all thirteen sealed direct heads and the deployable all-linear torch state."""
import json
from pathlib import Path
import sys
import zipfile
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;sys.path.insert(0,str(ROOT))
from binding import digest

def main():
    seal=json.loads((HERE/'head_seal.json').read_text());directory=ROOT/'working/direct_heads'
    paths={key+'.npz':row['header_sha256'] for key,row in seal['rows'].items()}
    paths['raw.pt']=seal['rows']['raw']['deployed_sha256']
    with zipfile.ZipFile(HERE/'direct_weights.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name in sorted(paths):
            if digest(directory/name)!=paths[name]:raise ValueError('model identity mismatch')
            archive.write(directory/name,name)
        archive.write(HERE/'head_seal.json','head_seal.json')
if __name__=='__main__':main()
