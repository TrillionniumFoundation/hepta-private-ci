"""Root-only metadata adapter: replace one source SHA, preserve all other bytes."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import re

OLD_SOURCE='f1e11b87bf4ecd6310e7ef810b4519211ab19221a8177b967104dab3612bf31a'
NEW_SOURCE='2581a4b8530081f285880b0f08cb27ac0dd41589e6930541bfdf9fd8ef3e71ce'
OLD_BINDING_BYTES=965934
OLD_BINDING_SHA='e455a51e2808651e49e60eb8c1a9798fb7ea80b5b002349853f8af2eef2c79c7'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(c,m):
    if not c:raise ValueError(m)
def encoded(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def parse(b):
    def unique(pairs):
        v={}
        for k,x in pairs:
            need(k not in v,'duplicate key');v[k]=x
        return v
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def stable(path,cap):
    need(path.is_absolute() and path.is_file() and not path.is_symlink(),'original regular file')
    st=path.stat();need(st.st_size<=cap,'original byte cap');raw=path.read_bytes();en=path.stat()
    need((st.st_size,st.st_mtime_ns,st.st_ctime_ns)==(en.st_size,en.st_mtime_ns,en.st_ctime_ns) and len(raw)==st.st_size,'stable complete original')
    return raw
def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def write(path,raw):
    with path.open('xb') as f:
        need(f.write(raw)==len(raw),'short write');f.flush();os.fsync(f.fileno())
    sync(path.parent);need(path.read_bytes()==raw,'whole output readback')
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original-binding',required=True);p.add_argument('--output',required=True)
    p.add_argument('--authorize-saved-data-readback',action='store_true');a=p.parse_args()
    need(a.authorize_saved_data_readback,'root authorization required for new reader source binding')
    source=Path(__file__).resolve().parents[1];mraw=stable(source/'SOURCE_MANIFEST.json',256<<10)
    need(sha(mraw)==NEW_SOURCE,'exact R7 manifest');mf=parse(mraw);seen=set()
    for row in mf['members']:
        name=row['path'];path=PurePosixPath(name)
        need(not path.is_absolute() and str(path)==name and all(x not in ('','.','..') for x in name.split('/')) and name not in seen,'source namespace')
        seen.add(name);raw=stable(source/name,8<<20)
        need((len(raw),sha(raw))==(row['bytes'],row['sha256']),'complete R7 source bytes')
    raw=stable(Path(a.original_binding),2<<20)
    need((len(raw),sha(raw))==(OLD_BINDING_BYTES,OLD_BINDING_SHA),'fixed actual R6 binding')
    obj=parse(raw)
    need(obj['source_manifest_sha256']==OLD_SOURCE and obj['authorized_saved_data_readback'] is True and obj['new_service_native_model_execution_authorized'] is False and obj['all_inputs_located'] is True and obj['missing']==[],'complete original read-only authorization')
    need([x['batch'] for x in obj['batches']]==list(range(24)) and all(len(x['stages'])==7 and len(x['artifacts'])==4 for x in obj['batches']),'24x7 chains and96 artifacts')
    pattern=rb'"source_manifest_sha256"\s*:\s*"('+OLD_SOURCE.encode()+rb')"'
    matches=list(re.finditer(pattern,raw));need(len(matches)==1,'one source-pin token')
    begin,end=matches[0].span(1);new=raw[:begin]+NEW_SOURCE.encode()+raw[end:]
    expected=dict(obj);expected['source_manifest_sha256']=NEW_SOURCE
    need(parse(new)==expected and len(new)==len(raw),'one-field and same-length byte edit only')
    need(raw[:begin]==new[:begin] and raw[end:]==new[end:],'all bytes outside source token preserved')
    out=Path(a.output);need(out.is_absolute() and not out.exists() and out.parent.is_dir(),'fresh absolute output')
    out.mkdir();sync(out);sync(out.parent)
    oldpin=write(out/'R6_ROOT_BINDING.original.json',raw);newpin=write(out/'ROOT_BINDING.json',new)
    request={'schema':'q13.root-owned.readonly-once.v3r7','argv':['python3','-I','-B','-u',str(source/'source/run_reader.py'),'--source-sha',NEW_SOURCE,'--binding',newpin['path'],'--binding-sha',newpin['sha256'],'--output','/dev/shm/root_q13_official_full_reader_r7_actual_29c21622_v1'],
             'authorized_to_execute_by_author':False,'root_sole_execution':True,'cpus':1,'memory_mib':1024,'maximum_wall_seconds':390,'scientific_calls':0}
    reqpin=write(out/'ROOT_READER_REQUEST.json',encoded(request))
    receipt={'schema':'repo-audit.q13-r7.exact-binding-adaptation.v1','passed':True,'old_binding':oldpin,'new_binding':newpin,'reader_request':reqpin,
             'old_reader_source':OLD_SOURCE,'new_reader_source':NEW_SOURCE,'only_replaced_byte_span':[begin,end],
             'all_other_original_bytes_unchanged':True,'service_chains_preserved':168,'artifacts_preserved':96,'all_history_and_order_unchanged':True,
             'reader_or_service_or_native_or_model_calls':0,'old_R6_failure_not_relabelled':True}
    rp=write(out/'ADAPTATION.json',encoded(receipt));print(encoded({'passed':True,'binding':newpin,'receipt':rp,'reader_executed':False}).decode(),end='')
if __name__=='__main__':main()
