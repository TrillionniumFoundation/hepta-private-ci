"""Independent saved-byte/journal/count readback; no interval function is called.

This validates retained structure, not by itself the mathematical truth of all
interval bounds. That follows from the reviewed source plus the retained inputs.
"""
from pathlib import Path
import argparse
import hashlib
import json
import zipfile
import profile as P
from journal import readback,encoded,write

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--actual',required=True)
    ap.add_argument('--output',required=True)
    args=ap.parse_args()
    root=Path(args.actual);out=Path(args.output)
    if out.exists():
        raise ValueError('Create-only independent readback destination')
    receipt=json.loads((root/'RECEIPT.json').read_bytes())
    report=readback(root)
    if receipt.get('passed') is not True or report['passed'] is not True:
        raise ValueError('Original successful evaluation required')
    index=json.loads((root/'INDEX.json').read_bytes())
    counts={};primitive={};row_ids=set();matrix=json.loads((root/'RESULT.json').read_bytes())
    for item in index['entries']:
        obj=json.loads((root/item['name']).read_bytes())
        if obj['event']!='return':
            continue
        counts[obj['label']]=counts.get(obj['label'],0)+1
        whole=obj['value'];result=whole['return'];trace=whole['internal_originals']
        if obj['label']=='strict.fixed_owner_row':
            key=(result['owner_record_id'],result['row_id'])
            if key in row_ids or len(result['node_returns'])!=21 or len(result['termination_paths'])!=21:
                raise ValueError('Complete row identity/count')
            row_ids.add(key)
        if trace is not None:
            if trace['pending'] is not None:
                raise ValueError('Incomplete internal primitive return')
            for kind,value in trace['returns']:
                primitive[kind]=primitive.get(kind,0)+1
    expected={'saved.fixed_input_admission':1,'strict.ln2':1,'strict.fixed_hard_terminal_table':48,
              'strict.fixed_owner_row':96,'strict.context':4,'strict.fixed_owner_comparison':1}
    if counts!=expected or matrix['counts']!=P.EXPECTED or report['calls']!=151 or report['records']!=302:
        raise ValueError('Fixed complete matrix count mismatch')
    for key,n in [('exp-point',16800),('exp-interval',8400),('log-point',2320),
                  ('log-interval',1160),('cubic-interval',1920),('ln2-series',1)]:
        if primitive.get(key)!=n:
            raise ValueError('Complete primitive count mismatch: '+key)
    archive=root/'ORIGINALS.zip';h=hashlib.sha256()
    with archive.open('rb') as f:
        while True:
            b=f.read(1024**2)
            if not b:
                break
            h.update(b)
    if h.hexdigest()!=receipt['archive']['sha256'] or archive.stat().st_size!=receipt['archive']['bytes']:
        raise ValueError('Original archive whole identity')
    members=[]
    with zipfile.ZipFile(archive) as z:
        if z.namelist()!=[x['name'] for x in receipt['archive']['members']]:
            raise ValueError('Full archive ordered inventory')
        for original in receipt['archive']['members']:
            name=original['name'];rh=hashlib.sha256();size=0
            with z.open(name) as f:
                while True:
                    b=f.read(1024**2)
                    if not b:
                        break
                    rh.update(b);size+=len(b)
            if size!=original['bytes'] or rh.hexdigest()!=original['sha256']:
                raise ValueError('Complete original archive member SHA/CRC/EOF')
            members.append({'name':name,'bytes':size,'sha256':rh.hexdigest()})
    result={'schema':'ndu.portable-strict-values.independent-saved-readback.v1',
            'passed':True,'journal':report,'call_counts':counts,'primitive_counts':primitive,
            'matrix_counts':matrix['counts'],'archive_sha256':h.hexdigest(),'members':members,
            'comparison':matrix['comparison'],'new_interval_or_model_or_gradient_calls':0,
            'scope':'all saved bytes and fixed structural joins; no interval recomputation'}
    write(out,encoded(result))
    print(json.dumps({'passed':True,'output':str(out),'members':len(members)}))

if __name__=='__main__':
    main()
