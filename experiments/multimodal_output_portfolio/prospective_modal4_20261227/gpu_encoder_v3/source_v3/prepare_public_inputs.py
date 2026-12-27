"""Create a strict public-only transport from an already admitted seven-window result.

This operator step reads the 28 observed payloads; never any private target.
No encoder, model, media decode, selection, cloud submission or network calls.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'science'))
from gpu_io import canonical,checked,descriptor,need,parse,path,stable,write

def main():
    p=argparse.ArgumentParser(allow_abbrev=False);p.add_argument('--binding',required=True)
    p.add_argument('--output',required=True);a=p.parse_args()
    binding=parse(stable(a.binding,1<<20));root=Path(a.output)
    need(binding['preparation_authorized'] is True and binding['publication_verified'] is True,
         'Actual source and public-output preparation approval')
    source=Path(__file__).resolve().parent
    manifest_raw=checked(binding['input_manifest']['path'],binding['input_manifest'],256<<10)
    manifest=parse(manifest_raw)
    source_raw=checked(binding['source_public_manifest']['path'],binding['source_public_manifest'],256<<10)
    need(all(manifest['source_public_manifest'][k]==binding['source_public_manifest'][k] for k in ('bytes','sha256')),
         'Exact original source public manifest')
    need(manifest['schema']=='ndu.modal4.prospective-gpu-input-seven.v2' and len(manifest['rows'])==7
         and manifest['private_descriptor_or_target_content_or_paths_present'] is False,
         'Only the explicit prospective GPU public projection')
    approval=parse(checked(binding['public_admission']['path'],binding['public_admission'],1<<20))
    need(approval['passed'] is True and approval['input_manifest']==binding['input_manifest']
         and approval['source_public_manifest']==binding['source_public_manifest'],
         'Root accepted complete upstream normal/archives/28 observed outputs')
    gpu=parse(checked(binding['gpu_binding']['path'],binding['gpu_binding'],1<<20))
    need(gpu['environment']['approval']=='root-frozen-before-model-load' and gpu['environment']['observed_only'] is False
         and gpu['execution_authorized'] is True and gpu['public_manifest']==descriptor(manifest_raw)
         and len(gpu['inputs'])==28,'Actual preselection environment and input lock')
    root.mkdir(mode=0o700,parents=False,exist_ok=False);files=[]
    def put(name,raw):
        written=write(path(root,name),raw)
        files.append({'name':name,'path':str(root/name),**descriptor(raw)})
    for i,row in enumerate(manifest['rows']):
        need(type(row['observed']) is list and len(row['observed'])==4,'TIAV four')
        for mode,record in enumerate(row['observed']):
            name='observed_%02d_%d.bin'%(i,mode)
            need(gpu['inputs'][i*4+mode]=={'ordinal':i,'mode':mode,'name':name,'source':record},
                 'Exact original source-to-flat mapping')
            put(name,checked(record['path'],record,1<<20))
    put('GPU_INPUT_MANIFEST.json',manifest_raw);put('SOURCE_PUBLIC_MANIFEST.json',source_raw)
    put('GPU_BINDING.json',checked(binding['gpu_binding']['path'],binding['gpu_binding'],1<<20))
    pins=parse(stable(source/'SCIENCE_SOURCES_MANIFEST.json',65536));bundle={}
    for name,pin in pins.items():
        raw=checked(source/'science'/name,pin,256<<10);bundle[name]={'text':raw.decode('utf8')}
    put('SCIENCE_SOURCES.json',canonical(bundle))
    need(len(files)==32 and all(0<r['bytes']<=4<<20 for r in files) and sum(r['bytes'] for r in files)<=8<<20,
         'Original bounded upload domain, not model assets')
    write(root/'PRIVATE_INPUT_MANIFEST.json',canonical({'schema':'hepta-private-input-manifest-v1',
        'owning_task':'ndu-prospective-seven-gpu-29c21622-v1','is_private':True,
        'license_name':'EPIC_100_public_observed_research','total_bytes':sum(r['bytes'] for r in files),'files':files}))
    print(json.dumps({'passed':True,'files':32,'public_observed_payload_reads':28,
        'private_target_reads':0,'new_selection_or_model_calls':0}),flush=True)

if __name__=='__main__':main()
