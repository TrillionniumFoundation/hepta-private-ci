"""Merge saved exposure strings only; no RNG, worlds, model or value evaluation."""
from pathlib import Path
import gzip,hashlib,json,shutil,zipfile
ROOT=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def write(path,obj):path.write_text(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+'\n')
def main():
    original=ROOT/'actual_originals';out=ROOT/'exposure4080';out.mkdir(exist_ok=False)
    source={}
    def read(rel,pin=None):
        b=(original/rel).read_bytes();digest=sha(b)
        if pin is not None and digest!=pin:raise ValueError('input SHA '+rel)
        source[rel]={'bytes':len(b),'sha256':digest};return b
    raw=read('inputs/known_signatures.jsonl','0e68393c91278d7478fc3252f04bceba790b624c632baa431f7af1dccbcf61e9')
    old=[json.loads(x) for x in raw.splitlines()]
    appendix=read('run/NEW_EXPOSURE_APPENDIX.private.json.gz')
    newrows=json.loads(gzip.decompress(appendix));new=[x['signature'] for x in newrows]
    worlds=json.loads(gzip.decompress(read('run/ALL_PUBLIC_WORLDS_BEFORE_EVALUATION.private.json.gz','211b0ba35837ef456555b0bec5fe50c627aa58c098d266cb0491c652c750d610')))
    aggregate=json.loads(read('run/WORLD_AGGREGATES.private.json'))
    result=json.loads(read('run/RESULT.json','92644320a5613975a897ba6803cab08ca4e64ad954871d6b26b9d7a317c97770'))
    protocol=read('PROTOCOL_FROZEN.json','c10cc650012f76e430616e2de360b1eea0c11d52ab9a8ad4141fce657330ddaf')
    entropy_complete=json.loads(read('run/ENTROPY_COMPLETE.json'));tape=read('run/ENTROPY_TAPE.private.bin')
    if len(tape)!=131072 or entropy_complete['sha256']!=sha(tape):raise ValueError('saved one-entropy tape identity')
    if len(old)!=3952 or len(set(old))!=3952 or len(new)!=128 or len(set(new))!=128 or set(old)&set(new):raise ValueError('complete disjoint unique sets')
    if len(worlds)!=len(aggregate) or len(worlds)!=128 or any(type(x) is not str for x in old+new):raise ValueError('complete string roles')
    for i,(a,w,v) in enumerate(zip(newrows,worlds,aggregate)):
        if a['signature']!=w['signature'] or (a['split'],a['index'])!=(w['split'],w['index']) or (a['split'],a['index'])!=(v['split'],v['index']) or sha(a['signature'].encode())!=v['signature_sha256']:raise ValueError('world/appendix/aggregate binding')
    combined=old+new
    if len(combined)!=len(set(combined)) or len(combined)!=4080 or not raw.endswith(b'\n'):raise ValueError('exact4080 union')
    encoded=raw+b''.join((json.dumps(s,ensure_ascii=True)+'\n').encode() for s in new)
    if [json.loads(x) for x in encoded.splitlines()]!=combined or not encoded.startswith(raw):raise ValueError('preserved old bytes and full new strings')
    binary=b''.join(hashlib.sha256(x.encode()).digest() for x in combined)
    if len(binary)!=130560 or len({binary[i:i+32] for i in range(0,len(binary),32)})!=4080:raise ValueError('full SHA bijection')
    (out/'NEXT_KNOWN4080.private.jsonl').write_bytes(encoded);(out/'NEXT_KNOWN4080.sha256.bin').write_bytes(binary)
    (out/'NEW128_EXPOSURE_APPENDIX.private.json.gz').write_bytes(appendix)
    (out/'ORIGINAL_ENTROPY_COMPLETE.json').write_bytes((original/'run/ENTROPY_COMPLETE.json').read_bytes())
    receipt={'schema':'hepta.WSP.complete-exposure4080-readonly-merge.v1','status':'EXACT_COMPLETE_UNION_VERIFIED','old_count':3952,'new_count':128,'intersection_count':0,'union_count':4080,'original3952_raw_prefix_unchanged':True,'all_new_full_strings_bound_to_saved_worlds_and_aggregate':True,'source':source,'result_sha256':source['run/RESULT.json']['sha256'],'protocol_sha256':sha(protocol),'entropy_tape_sha256':sha(tape),'original_scientific_entropy_calls':result['new_entropy_calls'],'merge_new_entropy_calls':0,'merge_new_worlds':0,'merge_Actor':0,'merge_DP':0,'merge_solver':0,'merge_backward':0,'full_jsonl':{'bytes':len(encoded),'sha256':sha(encoded)},'full_binary_sha_mirror':{'bytes':len(binary),'sha256':sha(binary)},'unknown_external_exposure_not_verified':True,'scope':'Actual known full semantic signatures only; this merge does not draw, reserve, or authorize a new evaluation.'}
    write(out/'MERGE_RECEIPT.json',receipt);shutil.copyfile(__file__,out/'MERGE_EXPOSURE_4080.py')
    files=[]
    for f in sorted(out.iterdir()):
        if f.is_file():files.append({'path':f.name,'bytes':f.stat().st_size,'sha256':sha(f.read_bytes())})
    write(out/'MANIFEST.json',{'files':files,'self_excluded':True})
    archive=ROOT/'Hepta_WSP_Exposure_Ledger_4080_20261218.private.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(out.iterdir()):z.write(f,f.name)
    print(json.dumps({'archive':str(archive),'bytes':archive.stat().st_size,'sha256':sha(archive.read_bytes()),'merged_file':receipt['full_jsonl'],'count':4080,'new_science':0}))
if __name__=='__main__':main()
