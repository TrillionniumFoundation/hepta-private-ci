"""After-only byte verification of the one completed native lifecycle.

No HIA service, scientific kernel, floating-point model or owner is imported.
The exact retained native observations are checked against the original inputs.
"""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import struct
import sys
import zipfile

ARCHIVE_SHA = 'cbccbbeb7181a976f2eab6eeeae642e4d7e30d7f4191b82d416214fd0260ac44'
RESULT_SHA = 'b82f2862ff77e6fa502b804df387693df45187ba5fa94f5e38a06e9e98d4d808'

def need(ok, why):
    if not ok:
        raise RuntimeError(why)

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def wire(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def create(path, raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())

def main():
    need(len(sys.argv)==5,'ARCHIVE PACKET_ROOT NEW_RETAINED_DIR REPORT')
    archive_path,packet,out,report_path=map(Path,sys.argv[1:])
    archive_raw=archive_path.read_bytes()
    need(pin(archive_raw)=={'bytes':851565,'sha256':ARCHIVE_SHA},'original whole archive')
    need(not out.exists() and not report_path.exists(),'create-only verification outputs')
    with zipfile.ZipFile(archive_path) as z:
        names=z.namelist()
        need(len(names)==len(set(names))==104 and z.testzip() is None,'full archive and CRC')
        manifest=json.loads(z.read('EXPORT_MANIFEST.json'))
        records=manifest['records']
        need(manifest['original_count']==len(records)==103 and manifest['original_bytes']==3122086,
             'complete original namespace extent')
        need({r['path'] for r in records}|{'EXPORT_MANIFEST.json'}==set(names),'exact namespace')
        data={}
        for r in records:
            path=PurePosixPath(r['path'])
            need(not path.is_absolute() and '..' not in path.parts and str(path)==r['path'],
                 'bounded relative archive name')
            raw=z.read(r['path'])
            need(pin(raw)=={k:r[k] for k in ('bytes','sha256')},'complete original member')
            data[r['path']]=raw
    need(pin(data['RESULT.json'])['sha256']==RESULT_SHA,'same completed original result')
    result=json.loads(data['RESULT.json'])
    need(result['completed'] and result['parameter_lifecycle_attempts']==1 and
         result['parameter_native_calls']==6 and not result['quality_qualified'] and
         result['model_calls']==result['training_calls']==0,'original result scope')
    protocol=json.loads((packet/'PROTOCOL.json').read_bytes())
    need(result['protocol']==pin((packet/'PROTOCOL.json').read_bytes()),'original protocol pin')
    scope=protocol['container_scope']
    parent=(packet/'inputs/BASELINE_RANK4.safetensors').read_bytes()
    candidate=(packet/'inputs/ANALYTIC_RANK4.safetensors').read_bytes()
    edits=json.loads((packet/'inputs/EDIT_TRIPLES.json').read_bytes())
    need(len(parent)==len(candidate)==16364 and pin(parent)['sha256']==scope['parent_sha256']
         and pin(candidate)['sha256']==scope['candidate_sha256'],'original full parent/candidate')
    need(data['STAGED.safetensors']==candidate and data['RESTORED.safetensors']==parent,
         'full forward/inverse bytes equal original frozen files')
    start,end=scope['target_start'],scope['target_end']
    need((start,end)==(936,13224) and parent[:start]==candidate[:start]
         and parent[end:]==candidate[end:],'all non-target bytes preserved')
    need(len(edits)==3072 and [v[0] for v in edits]==list(range(3072)),
         'one complete ordered write set')
    need(hashlib.sha256(wire(edits)).hexdigest()==scope['write_set_sha256'],'fixed write-set digest')
    old=struct.unpack('<3072I',parent[start:end]);new=struct.unpack('<3072I',candidate[start:end])
    need(all([i,a,b]==edits[i] and a!=b for i,(a,b) in enumerate(zip(old,new))),
         'all3072 actual changed words equal original plan')
    by_sha={}
    for r in records:
        by_sha.setdefault(r['sha256'],[]).append(r['path'])

    def retained(artifact, size=None):
        paths=by_sha.get(artifact['sha256'],[])
        need(bool(paths),'referenced original retained artifact bytes')
        raw=data[paths[0]]
        need(all(data[p]==raw for p in paths),'duplicate digest objects have same actual bytes')
        need(size is None or len(raw)==size,'referenced artifact extent')
        return raw,paths

    page_receipts=json.loads(data['NATIVE_PAGE_RECEIPTS.json'])
    cost=json.loads(data['PARAMETER_COST.json'])
    need(len(page_receipts)==len(cost['calls'])==6 and cost['status']=='complete'
         and cost['stage_key']==scope['stage_request_key'] and cost['pages_charged']==6
         and cost['native_calls_charged']==6,'single complete whole transaction ledger')
    page_checks=[]
    for sequence,(receipt,call) in enumerate(zip(page_receipts,cost['calls'])):
        forward=sequence<3; page=sequence%3; offset=page*1024
        need(call['sequence']==sequence and call['native_receipt']==receipt
             and call['outcome']=='complete' and call['actual_native_calls']==1,
             'same original page and cumulative charge')
        need(call['operation']==scope['stage_request_key' if forward else 'inverse_request_key'],
             'same fixed forward/inverse keys')
        need(receipt['termination_confirmed'] and receipt['result']['status']=='returned'
             and receipt['result']['values']==[0],'original successful native result')
        current=(parent if forward else candidate)[start+4*offset:start+4*(offset+1024)]
        wanted=(candidate if forward else parent)[start+4*offset:start+4*(offset+1024)]
        local=[(i-offset,a,b) if forward else (i-offset,b,a) for i,a,b in edits[offset:offset+1024]]
        expected_input=(struct.pack('<8Q',int.from_bytes(b'HPF32PG1','little'),1,1024,1024,32,0,0,0)
                        +current+current+b''.join(struct.pack('<QII',*e) for e in local))
        buffers=receipt['result']['buffers']
        need(len(buffers)==2 and [b['argument'] for b in buffers]==[0,1],
             'actual input and output captures')
        input_raw,input_paths=retained(buffers[0]['artifact'],24640)
        output_raw,output_paths=retained(buffers[1]['artifact'],4096)
        need(input_raw==expected_input and output_raw==wanted,
             'all actual native page input/output words match full fixed plan')
        need(pin(input_raw)['sha256']==buffers[0]['sha256'] and
             pin(output_raw)['sha256']==buffers[1]['sha256'],'full native capture identity')
        page_checks.append({'sequence':sequence,'phase':'forward' if forward else 'inverse',
                            'page':page,'words':1024,'input':pin(input_raw),'output':pin(output_raw),
                            'captured_input_paths':input_paths,'captured_output_paths':output_paths})
    parent_head=json.loads(data['PARENT_HEAD.json']);head=json.loads(data['FINAL_HEAD.json'])
    need(head['generation']==0 and head['epoch']==2 and head['state']=='ready'
         and head['artifact']==parent_head['artifact'] and head['reservation'] is None
         and head['pending_stage'] is None and head['candidate_artifact'] is None,
         'original active parent and generation after full inverse')
    lease=json.loads(data['CODE_LEASE.json']);release=json.loads(data['LEASE_RELEASE.json'])
    need(hashlib.sha256(wire(lease)).hexdigest()==cost['lease_sha256'] and release['released']
         and release['artifact_retained'] and lease['generation']==release['generation'],
         'same original code lease and confirmed release')
    observations=json.loads(data['ADMISSION_MEASUREMENTS.json'])
    need(observations['planned_workload_complete'],'normal admission complete')
    admission_counts={}
    for group in ('native_runs','reference_runs'):
        counts=[]
        for arm in ('baseline','candidate'):
            item=observations[group][arm]
            if group=='native_runs':item=item['normal']
            need(item['status']=='returned' and item['termination_confirmed'] and item['returncode']==0,
                 'normal admission actual termination')
            report=item['report']
            need(report['complete'] and report['completed_cases']==1 and report['observations'][0]['values']==[0],
                 'one original admission case per arm')
            counts.append(report.get('measured_calls',report['completed_cases']))
        admission_counts[group]=counts
    need(admission_counts=={'native_runs':[1,1],'reference_runs':[1,1]},'separate2native/2VM admission')
    for name,raw in data.items():
        create(out/name,raw)
    report={'schema':'whole3072-original-evidence-byte-verification-v1','completed':True,
            'archive':pin(archive_raw),'original_files':103,'original_bytes':3122086,
            'original_result':pin(data['RESULT.json']),'full_parent':pin(parent),
            'full_candidate':pin(candidate),'full_inverse':pin(data['RESTORED.safetensors']),
            'all3072_words_match_fixed_plan':True,'all_non_target_bytes_preserved':True,
            'native_page_byte_checks':page_checks,'actual_normal_admission':admission_counts,
            'same_code_lease_released':True,'active_parent_unchanged':True,'generation':0,'epoch':2,
            'cost_ledger':pin(data['PARAMETER_COST.json']),
            'native_page_child_cpu_ns':sum(r['child_cpu_ns'] for r in page_receipts),
            'native_page_wall_ns':sum(r['wall_ns'] for r in page_receipts),
            'host_transaction_cpu_ns':cost['host_spent_ns'],'native_cpu_cap_charged_ns':cost['native_cpu_charged_ns'],
            'new_hia_native_model_owner_or_science_calls':0,'quality_qualified':False,
            'scope':'after-only verification of retained original bytes; not a new admission or quality decision'}
    create(report_path,wire(report)+b'\n')
    print(json.dumps({'completed':True,'report':str(report_path),'report_identity':pin(report_path.read_bytes()),
                      'retained_originals':103,'all_native_page_words_checked':6144},sort_keys=True))

if __name__=='__main__':
    main()
