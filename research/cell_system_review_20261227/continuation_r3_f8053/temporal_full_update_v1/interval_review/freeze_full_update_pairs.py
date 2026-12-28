"""Data-only extraction from complete original dispatch bytes; no model calls."""
import argparse,gzip,hashlib,json,re,struct
from pathlib import Path
Q=1<<40;P=37212;STATE=37220;EVENT=37476;FORWARD=42696;FULL=80677;NEW_STATE=117889;OUT_WORDS=118147
ELF='d209645112fc8338bf79677d13b8bbd7f76778a542047b585039eca60ea8f9df'
DESIGN='4ab0671d1394971c4d86b44c3b712c1a94ecc6379a5ec221d02fe7113fa2e1ab'
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def put(path,x):path.write_bytes(json.dumps(x,indent=2,sort_keys=True).encode()+b'\n')
def words(b):
    if len(b)%8:raise ValueError('non-word byte count')
    return list(struct.unpack('<'+'q'*(len(b)//8),b))
def masks():
    specs=[('input',64,32)]+[(f'layer{i}.{k}',64,64)for i in range(2)for k in ('drive','time','gate','out')]
    specs += [('head.'+f,4,64)for f in ('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')]
    active=set();fixed=set();at=0
    for name,rows,cols in specs:
        active.update(range(at,at+rows*cols));at+=rows*cols
        target=active if name.startswith('layer')and not name.endswith('.out') else fixed
        target.update(range(at,at+rows));at+=rows
    assert at==P and len(active)==36992 and len(fixed)==220
    return active,fixed
def main():
    p=argparse.ArgumentParser()
    for n in ('qualification','interval-source','output'):p.add_argument('--'+n,type=Path,required=True)
    for n in ('manifest','dispatch','summary'):p.add_argument('--expected-'+n+'-sha256',required=True)
    a=p.parse_args();root=a.qualification;raw={}
    for n,h in [('manifest.json',a.expected_manifest_sha256),('dispatch.jsonl',a.expected_dispatch_sha256),('summary.json',a.expected_summary_sha256)]:
        raw[n]=(root/n).read_bytes()
        if sha(raw[n])!=h:raise ValueError('qualification identity '+n)
    meta=json.loads(raw['manifest.json']);summary=json.loads(raw['summary.json'])
    if meta['artifact_sha256']!=ELF or meta['design_sha256']!=DESIGN:raise ValueError('native/design identity')
    dispatch=[json.loads(x)for x in raw['dispatch.jsonl'].splitlines()]
    if len(dispatch)!=summary['actual_native_calls'] or len(dispatch)!=50:raise ValueError('incomplete roster')
    if [x['call_number']for x in dispatch]!=list(range(1,51)):raise ValueError('call journal order')
    if len({x['case']for x in dispatch})!=50:raise ValueError('duplicate calls')
    starts_raw=(root/'dispatch_started.jsonl').read_bytes();starts=[json.loads(x)for x in starts_raw.splitlines()]
    if [(x['case'],x['call_number'])for x in starts]!=[(x['case'],x['call_number'])for x in dispatch]:raise ValueError('intent pairing')
    active,fixed=masks();accepted={};proofs=[];files={};native_bytes=0;inputs={}
    a.output.mkdir(parents=True,exist_ok=False)
    def read(name,size,digest):
        path=root/name
        if not re.fullmatch(r'[A-Za-z0-9_.-]+',name)or path.is_symlink():raise ValueError('raw filename')
        b=path.read_bytes()
        if len(b)!=size or sha(b)!=digest:raise ValueError('raw identity '+name)
        files[name]={'bytes':len(b),'sha256':sha(b)}
        return b
    for row in dispatch:
        name=row['case'];status=row['status']
        if str(status)!=row['status_decimal']:raise ValueError('status serialization')
        request=read(row['request_file'],row['request_bytes'],row['request_sha256'])
        inputs[name]=request
        output=read(row['output_file'],row['output_bytes'],row['output_sha256'])
        native_bytes+=len(request)+len(output)
        if row['role']=='abi_overlap':
            before=read(row['allocation_before_file'],row['allocation_bytes'],row['allocation_before_sha256'])
            after=read(row['allocation_after_file'],row['allocation_bytes'],row['allocation_after_sha256'])
            if status!=4<<32 or before!=after:raise ValueError('overlap guard/identity')
            if before[:len(request)]!=request or output!=after[row['output_offset_bytes']:row['output_offset_bytes']+len(output)]:
                raise ValueError('overlap image binding')
            continue
        after_input=read(row['input_after_file'],len(request),row['input_after_sha256'])
        if after_input!=request:raise ValueError('readonly input modified')
        if status!=0:
            if output!=b'\xa5'*len(output):raise ValueError('normal refusal modified output')
            continue
        inp=words(request);out=words(output);n=inp[1];rate=inp[-1]
        if not 1<=n<=16 or inp[:8]!=[6,n,64,2,32,28,P,40] or len(inp)!=EVENT+n*61+1:raise ValueError('accepted input layout')
        if not 0<=rate<=Q or str(rate)!=row['rate_q40_decimal']:raise ValueError('accepted rate')
        if len(out)!=OUT_WORDS or out[:8]!=[5,n,64,2,32,28,P,40]:raise ValueError('accepted output layout')
        before=inp[8:STATE];after=out[FULL:NEW_STATE];gradient=out[FORWARD:FORWARD+P]
        changed=0
        for i in range(P):
            if abs(gradient[i])>65536*Q:raise ValueError('credit domain')
            step=(abs(rate*gradient[i])//Q)*(-1 if gradient[i]<0 else 1) if i in active else 0
            if after[i]!=before[i]-step:raise ValueError('native masked AXPY mismatch')
            if i in fixed and (before[i]!=0 or after[i]!=0):raise ValueError('fixed parameter changed')
            changed+=before[i]!=after[i]
        old_loss,new_loss=out[FULL-1],out[-2]
        if changed!=out[-1] or out[NEW_STATE:NEW_STATE+256]!=[Q//2]*256:raise ValueError('trailer mismatch')
        if (rate==0 and (changed or old_loss!=new_loss)) or (rate>0 and (changed==0 or old_loss-new_loss<32)):
            raise ValueError('native acceptance mismatch')
        initial=inp[STATE:EVENT]
        rows=[[inp[EVENT+t*33],inp[EVENT+t*33+1:EVENT+(t+1)*33]]for t in range(n)]
        at=EVENT+n*33;targets=[inp[at+t*28:at+(t+1)*28]for t in range(n)]
        if any(not 0<=v<=Q for v in initial)or any(r[0]not in (0,1)or any(abs(v)>Q for v in r[1])for r in rows):raise ValueError('state/event domain')
        if any(abs(v)>Q for t in targets for v in t):raise ValueError('target domain')
        pair={'name':name,'role':row['role'],'native_status':0,'rate_q40_decimal':str(rate),
              'request_sha256':sha(request),'output_sha256':sha(output),
              'parameters_before':before,'parameters_after':after,'initial_state':initial,'rows':rows,'targets':targets,
              'native_before_loss_q40_decimal':str(old_loss),'native_after_loss_q40_decimal':str(new_loss)}
        accepted[name]=pair
        packed=gzip.compress(canon(pair),mtime=0);file=name+'.json.gz';(a.output/file).write_bytes(packed)
        proofs.append({'name':name,'file':file,'bytes':len(packed),'sha256':sha(packed)})
    for episode in ('mixed_16_no_reset','mixed_16_reset'):
        candidates=[v for k,v in accepted.items()if k.startswith(episode+'_rate_')and int(v['rate_q40_decimal'])>0]
        if not candidates:raise ValueError('missing accepted positive grid candidate')
        winner=max(candidates,key=lambda x:int(x['rate_q40_decimal']))
        selected=summary['selected_followups'][episode]
        if selected['native_source_case']!=winner['name']or selected['rate_q40_decimal']!=winner['rate_q40_decimal']:
            raise ValueError('selection changed')
        follow=words(inputs[episode+'_selected_followup']);old=words(inputs[winner['name']])
        if follow[:8]!=old[:8]or follow[8:STATE]!=winner['parameters_after']or follow[STATE:]!=old[STATE:]:
            raise ValueError('followup changed boundary or selected rate')
    inventory_raw=(root/'ENDPOINT_REQUEST_MANIFEST.json').read_bytes();inventory=json.loads(inventory_raw)
    for group,predicate in [('positive',lambda r:r>0),('zero',lambda r:r==0)]:
        expected={k for k,v in accepted.items()if predicate(int(v['rate_q40_decimal']))}
        if expected!={x['case']for x in inventory[group]}:raise ValueError('endpoint inventory incomplete')
        for item in inventory[group]:
            d=json.loads(read(item['file'],item['bytes'],item['sha256']));pair=accepted[item['case']]
            if d['request_sha256']!=pair['request_sha256']or d['output_sha256']!=pair['output_sha256']:
                raise ValueError('endpoint descriptor binding')
            if d['native_loss_before_q40_decimal']!=pair['native_before_loss_q40_decimal']or d['native_loss_after_q40_decimal']!=pair['native_after_loss_q40_decimal']:
                raise ValueError('endpoint descriptor objective')
    review={'schema':'hepta.full-update.raw-binary-extraction.v1','native_artifact_sha256':ELF,
            'original_manifest_sha256':sha(raw['manifest.json']),'original_summary_sha256':sha(raw['summary.json']),
            'original_dispatch_sha256':sha(raw['dispatch.jsonl']),'intent_sha256':sha(starts_raw),
            'endpoint_inventory_sha256':sha(inventory_raw),'complete_calls':50,'raw_request_output_bytes_checked':native_bytes,
            'accepted_outputs':len(accepted),'checked_files':files,'new_model_evaluations':0,'new_native_calls':0,
            'native_qualification_ok':summary['native_qualification_ok'],'all_accepted_endpoints_included':True}
    put(a.output/'RAW_BINARY_REVIEW.json',review)
    manifest={'schema':'hepta.full-update.frozen-interval-pairs.v1','pairs':proofs,
              'all_native_accepted_positive_names':sorted(k for k,v in accepted.items()if int(v['rate_q40_decimal'])>0),
              'all_native_accepted_zero_names':sorted(k for k,v in accepted.items()if int(v['rate_q40_decimal'])==0),
              'interval_source_sha256':sha(a.interval_source.read_bytes()),
              'raw_binary_review_sha256':sha((a.output/'RAW_BINARY_REVIEW.json').read_bytes()),
              'native_qualification_ok':summary['native_qualification_ok'],'source_design_sha256':DESIGN,
              'native_artifact_sha256':ELF,'new_model_evaluations':0,'new_native_calls':0}
    put(a.output/'FROZEN_PAIRS.json',manifest)
    print(json.dumps({'pairs':len(proofs),'positive':len(manifest['all_native_accepted_positive_names']),
        'zero':len(manifest['all_native_accepted_zero_names']),'manifest_sha256':sha((a.output/'FROZEN_PAIRS.json').read_bytes()),
        'new_model_evaluations':0,'new_native_calls':0}))

if __name__=='__main__':main()
