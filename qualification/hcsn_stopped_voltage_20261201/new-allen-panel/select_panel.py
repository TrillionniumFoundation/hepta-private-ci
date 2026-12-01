"""Enumerate every known prior and choose a new external set solely from Allen cell metadata."""
from pathlib import Path
import re,gzip,json,hashlib,argparse


def select(root,catalog,output):
    raw=gzip.decompress(catalog.read_bytes());data=json.loads(raw);assert data['success']
    cells=[v for v in data['msg'] if v['donor__species']=='Mus musculus' and v['erwkf__id']]
    bydon={};specmap={}
    for rec in sorted(cells,key=lambda r:r['specimen__id']):
        d,s,f=(int(rec[k]) for k in ('donor__id','specimen__id','erwkf__id'));bydon.setdefault(d,dict(donor=d,specimen=s,nwb_file_id=f));specmap[s]=d
    prior={};donors=set(bydon);specimens=set(specmap);known=set()
    files=sorted(list((root/'upstream').glob('*candidates.json'))+list((root/'upstream').glob('*manifest.json*'))+list((root/'prior_ids').glob('*.json*')))
    for p in files:
        b=p.read_bytes();payload=gzip.decompress(b) if p.suffix=='.gz' else b
        ids={int(x) for x in re.findall(rb'(?<![0-9a-fA-F])[0-9]{9}(?![0-9a-fA-F])',payload)}
        matched=(ids&donors)|{specmap[i] for i in ids&specimens}
        known|=matched;prior[p.name]=dict(source_sha256=hashlib.sha256(b).hexdigest(),donors=sorted(matched))
    salt='hcsn-held-mouse-native-margin-20261201-v1:';available=sorted(donors-known,key=lambda d:hashlib.sha256((salt+str(d)).encode()).digest());selected=[dict(bydon[d],rank=i+1,order_sha256=hashlib.sha256((salt+str(d)).encode()).hexdigest(),role='primary' if i<24 else 'reserve') for i,d in enumerate(available[:32])]
    assert len(known)>=326 and len(selected)==32
    census=dict(official_url='https://api.brain-map.org/api/v2/data/query.json?criteria=model%3A%3AApiCellTypesSpecimenDetail%2Crma%3A%3Aoptions%5Bnum_rows%24eqall%5D',metadata_raw_sha256=hashlib.sha256(raw).hexdigest(),all_species_rows=len(data['msg']),mouse_specimens=len(cells),mouse_donors=len(donors),prior_excluded=len(known),remaining=len(available),source_matches=prior,excluded_ids=sorted(known),ordered=selected)
    output.write_text(json.dumps(census,sort_keys=True,indent=2)+'\n');print(len(cells),len(bydon),len(known),len(available),len(selected))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('root','catalog','output'):p.add_argument(k,type=Path)
    select(**vars(p.parse_args()))
