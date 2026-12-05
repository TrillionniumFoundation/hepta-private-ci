"""Storage-only semantic publication; all original experiment bytes remain immutable."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
import gzip
import hashlib
import json
import shutil
import zipfile
import checkpoint_words


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def enc(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def main():
    root=Path(__file__).resolve().parent
    originals=root/'originals'
    bundle=root/'public_bundle'
    bundle.mkdir(exist_ok=False)
    result=json.loads((originals/'quality/RESULT.json').read_bytes())
    recipes=[]
    def write(path,data):
        assert len(data)<=512000, (path,len(data))
        p=bundle/path;p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(data)
        return {'storage':path,'stored_bytes':len(data),'stored_sha256':sha(data)}
    names=[item['path'] for item in json.loads((originals/'FILES.json').read_bytes())['files']]+['FILES.json']
    for name in names:
        raw=(originals/name).read_bytes()
        recipe={'path':name,'bytes':len(raw),'sha256':sha(raw)}
        if name.endswith('.pt'):
            role='original' if name.endswith('/model.pt') else 'edited'
            _, mapping=checkpoint_words.read_state(raw,result['model_build_and_edit'][role]['tensors'])
            groupbytes=defaultdict(bytearray); pieces=[]
            with zipfile.ZipFile(BytesIO(raw)) as z:
                infos=sorted(z.infolist(),key=lambda info:info.header_offset)
                assert infos[0].header_offset==0
                for i,info in enumerate(infos):
                    tensor=mapping.get(info.filename)
                    group='metadata'
                    if tensor is not None:
                        parts=tensor.split('.')
                        group='_'.join(parts[:2]) if parts[0]=='stages' else parts[0]
                    lo=info.header_offset;hi=infos[i+1].header_offset if i+1<len(infos) else z.start_dir
                    block=raw[lo:hi]
                    pieces.append({'group':group,'offset':len(groupbytes[group]),'bytes':len(block),
                                   'source_offset':lo,'zip_member':info.filename,'tensor_name':tensor})
                    groupbytes[group].extend(block)
                pieces.append({'group':'metadata','offset':len(groupbytes['metadata']),
                               'bytes':len(raw)-z.start_dir,'source_offset':z.start_dir,
                               'zip_member':'CENTRAL_DIRECTORY_AND_TRAILER','tensor_name':None})
                groupbytes['metadata'].extend(raw[z.start_dir:])
            groups={}
            for group,data in sorted(groupbytes.items()):
                stored=write('storage/checkpoints/'+role+'/'+group+'.records.gz',gzip.compress(bytes(data),compresslevel=9,mtime=0))
                groups[group]=dict(stored,raw_bytes=len(data),raw_sha256=sha(data))
            recipe.update(kind='torch_zip_members_by_named_module',groups=groups,pieces=pieces)
        elif name in ('quality/FORWARD_JOURNAL.jsonl','quality/PREDICTION_COUNTS.jsonl','quality/PREPROCESSING.jsonl'):
            groups=defaultdict(list)
            for position,line in enumerate(raw.splitlines(keepends=True)):
                item=json.loads(line)
                key=item['split'] if name.endswith('PREPROCESSING.jsonl') else '_'.join([item['split'],item['condition'],item['model']])
                groups[key].append((position,line))
            paths=[]
            for group,rows in sorted(groups.items()):
                data=b''.join(line for _,line in rows)
                stored=write('storage/'+name.removesuffix('.jsonl')+'/'+group+'.jsonl.gz',gzip.compress(data,compresslevel=9,mtime=0))
                paths.append(dict(stored,group=group,line_positions=[i for i,_ in rows],raw_bytes=len(data),raw_sha256=sha(data)))
            recipe.update(kind='jsonl_by_split_condition_model',groups=paths,lines=sum(len(v) for v in groups.values()))
        elif len(raw)>512000:
            stored=write('storage/gzip/'+name+'.gz',gzip.compress(raw,compresslevel=9,mtime=0))
            recipe.update(kind='whole_file_gzip',**stored)
        else:
            recipe.update(kind='original_file',**write('original/'+name,raw))
        recipes.append(recipe)
    record={'schema':'hepta.weights2fix.semantic-archive.v1','original_files':recipes,
            'original_evidence_archive_sha256':'c0ed86327153922186b9d15da9455a72893e34ec67cb11583584418190a3023d',
            'original_evidence_archive_bytes':3431441,'original_evidence_manifest_sha256':'cd67e77f0e841853f06803fe09454857c005e36d25977f1ccbf1a1db34b609e4',
            'storage_only':True,'scientific_originals_modified':False,'blob_limit_bytes':512000,
            'checkpoint_grouping':'Native ZIP member records grouped by named network module/stage; all local headers and central directory restored exactly.',
            'ledger_grouping':'Complete unmodified JSONL records by split/condition/model; retained original line positions reconstruct exact order.'}
    write('STORAGE_MANIFEST.json',enc(record))
    for name in ('checkpoint_words.py','EXACT_PARAMETER_PATCH.json','build_bundle.py'):
        write(name,(root/name).read_bytes())
    print(json.dumps({'original_files':len(recipes),'stored_files':sum(p.is_file() for p in bundle.rglob('*')),
                      'max_blob_bytes':max(p.stat().st_size for p in bundle.rglob('*') if p.is_file()),
                      'stored_bytes':sum(p.stat().st_size for p in bundle.rglob('*') if p.is_file())}))


if __name__=='__main__':
    main()
