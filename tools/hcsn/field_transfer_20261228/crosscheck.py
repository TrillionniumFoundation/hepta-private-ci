"""Independent cross-check against physical stream measurements. No registry interfaces."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np


def verify(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(a):
    return sha256(a).hexdigest()


def file_digest(path):
    with path.open('rb') as f:
        return sha256(f.read()).hexdigest()


def trial(archive,index,measured,verified,models,edits,work):
    root = json.loads(index.read_bytes())
    pins = {v['size']:v for v in map(json.loads,measured.read_text().splitlines())}
    checks = {v['size']:v for v in map(json.loads,verified.read_text().splitlines())}
    verify(set(pins)==set(checks)==set(root['profiles'])=={'0.1B','0.5B','1B'},'scope')
    output = {}
    verify(file_digest(archive/'graph.py')==root['decoder_sha256'],'decoder')
    for size,profile in root['profiles'].items():
        row,ref = checks[size],pins[size]
        verify(row['active']==ref['active_aggregate'] and row['base']==ref['parent_and_edits']['base']
               and row['first']==ref['parent_and_edits']['first']
               and row['verified_active_tensors']==ref['parent_and_edits']['tensors']
               and row['parameters']==ref['parent_and_edits']['parameters'],'CPU reference')
        parts = []
        for kind in ('stem','event'):
            f = archive/size/(kind+'.json')
            verify(file_digest(f)==row[kind]==profile[kind+'_sha256'],'descriptor')
            spec = json.loads(f.read_bytes())['spec']
            objects = profile[kind+'_parts']
            verify(2<=len(objects)<=16,'number')
            for i,part in enumerate(objects):
                blob = archive/size/part['file']
                width = {'F32LE':4,'F64LE':8}[part['encoding']]
                recorded = spec['numerical_parts'][i]
                verify(part['index']==i and part['bytes']==blob.stat().st_size==part['elements']*width
                       and 0<part['bytes']<=2**26 and file_digest(blob)==part['payload_sha256']
                       and recorded['layout_sha256']==part['layout_sha256'],'part identity')
                position = 0
                values = np.fromfile(blob,dtype='<f4' if width==4 else '<f8')
                verify(np.isfinite(values).all(),'finite')
                for term in recorded['layout']['variables']:
                    n = int(np.prod(term['shape']))
                    verify(position==term['element_offset'] and term['byte_offset']==position*width
                           and term['byte_length']==n*width and n>0,'offset or size')
                    position += n
                verify(position==len(values),'coverage')
                parts.append(part['bytes'])
        output[size]=dict(base_and_actual_match=True,complete_payloads=len(parts),
                          largest_payload=max(parts),stored_numeric_bytes_including_event=sum(parts))
    # Exercise the optional disk writer in a fresh process with only graph files and the index.
    # Limit its retained expansion to the 0.1B variant. Larger variants were expanded as streams.
    with tempfile.TemporaryDirectory(dir=work) as td:
        size = '0.1B'
        out = Path(td)/'artifacts'
        proc = subprocess.run([sys.executable,'-I','-B',str((archive/'graph.py').resolve()),
                               str(archive.resolve()),str(index.resolve()),size,'--out',str(out)],
                              cwd=td,text=True,capture_output=True,check=True)
        verify(json.loads(proc.stdout)==checks[size],'cold result')
        raw = json.loads((out/size/'layout.json').read_bytes())
        source = json.loads((models/size/'manifest.json').read_bytes())
        count = 0
        for new,old in zip(raw['tensors'],source['tensors'],strict=True):
            verify(new['name']==old['name'] and new['shape']==old['shape'],'identity')
            if new['name']=='blocks.0.drive.weight':
                values = np.load(edits/size/'drive_00.npy',allow_pickle=False).tobytes()
            else:
                values = b''.join(np.load(models/size/c['file'],allow_pickle=False).tobytes()
                                  for c in old['chunks'])
            verify(values==(out/size/new['file']).read_bytes(),'disk tensor')
            count += len(values)
        output[size].update(written_and_read_tensors=len(raw['tensors']),written_and_read_bytes=count)
    return dict(profiles=output,index_sha256=file_digest(index),decoder_sha256=root['decoder_sha256'])


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    for name in ('archive','index','measured','verified','models','edits'):
        cli.add_argument(name,type=Path)
    cli.add_argument('--work',type=Path)
    args = cli.parse_args()
    print(json.dumps(trial(**vars(args)),indent=2,sort_keys=True))
