"""Combine completed individual records, keeping per-question success flags."""
import json,sys
from pathlib import Path

def combine(folder):
    out={}
    for split in ('train','test'):
        out[split]={}
        modes=['original','bf16','shift','adam','adam_ste','adam_structure']
        if split=='train':
            modes+=['fp32','head0','head1','head2','head3']
        for mode in modes:
            r=json.loads((folder/('arm-'+split+'-'+mode+'.json')).read_bytes())
            assert r['split']==split and r['mode']==mode
            out[split][mode]=r
    return out
if __name__=='__main__':
    print(json.dumps(combine(Path(sys.argv[1])),indent=2,sort_keys=True))
