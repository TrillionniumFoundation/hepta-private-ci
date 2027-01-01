"""Independent saved-byte native journal review; no model or native invocation."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

Q = 1 << 24
BASE = 'tools/hcsn/direct_stem_20261227/'
SOURCE = '48a55c78400ecb5a5d83e7310f5a9e78585f5355e11c79baec588560320e5bbf'
ELF = '2f2ee4cbc8bb4f4cd9b1c4589057ca07f61b5c16e79a02ab7efc84ddd642e028'
PROFILE = 'a086dc550d29ad61c09636cffe908c67ebe57f82336c3513ca7f022b5d39f14b'


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def verify(root, output):
    root, output = Path(root), Path(output)
    control = json.loads((output/'RUN_CONTROL.json').read_bytes())
    sources = json.loads((output/'SOURCE_MANIFEST.json').read_bytes())
    need(control['passed'] is True and control['source_identities'] == sources, 'run/source control')
    for name, identity in sources.items():
        data = (root/name).read_bytes()
        need(len(data) == identity['bytes'] and sha(data) == identity['sha256'], 'source: '+name)
    need(sources[BASE+'hia_renewal/native_renewal.py']['sha256'] == SOURCE, 'repaired source')
    need(sha(base64.b64decode((root/BASE/'hia_renewal/renewal.so.base64').read_text())) == ELF, 'ELF')
    original = output/'qualification'
    need(not (original/'FAILURE.json').exists(), 'failure control present')
    rb = (original/'QUALIFICATION.json').read_bytes()
    report = json.loads(rb)
    need(report['passed'] is True and report['python_optimize'] == 0, 'qualification gates')
    need((report['runtime_source_sha256'],report['native_sha256'],report['profile_sha256']) ==
         (SOURCE,ELF,PROFILE), 'qualification identities')
    tb = (original/'TRAJECTORIES.json').read_bytes()
    need(sha(tb) == report['trajectory_sha256'] and len(tb) == report['trajectory_bytes'], 'trace bytes')
    traces = json.loads(tb)
    need(len(traces) == 12 and all(len(t['steps']) == 512 for t in traces), 'trace count')
    expected, error, ode_error = {}, [0.,0.], 0.
    for t in traces:
        for i,row in enumerate(t['steps']):
            key = json.dumps(['trajectory',t['profile'],t['initial'],i])
            need(len(row) == 8 and key not in expected, 'trace shape/location')
            expected[key] = tuple(row[2:4])
            for j in range(2):
                error[j] = max(error[j],abs(row[2+j]/Q-row[4+j]))
                ode_error = max(ode_error,abs(row[6+j]-row[4+j]))
    need(error == report['maximum_state_errors'] and ode_error == report['independent_rk4_affine_max_error'], 'saved error maxima')
    service = [x for x in json.loads((root/BASE/'hia_renewal/workload.json').read_bytes())['cases'] if x['expected']['status']=='returned']
    need(len(service) == 256, 'service count')
    h, previous, size, count = hashlib.sha256(), '0'*64, 0, 0
    pending, terminal, returned = None, None, []
    path = original/'NATIVE_RETURNS.jsonl'
    need(path.stat().st_size <= 64*1024*1024, 'journal byte bound')
    with path.open('rb') as stream:
        for line in stream:
            need(len(line) <= 256*1024 and line.endswith(b'\n'), 'record framing')
            r = json.loads(line)
            need(canonical(r) == line and r['sequence'] == count and r['previous_sha256'] == previous, 'canonical chain')
            kind,d = r['kind'],r['data']
            need(terminal is None, 'record after terminal')
            if count == 0:
                need(kind=='header' and (d['runtime_source_sha256'],d['native_sha256'],d['profile_sha256'])==(SOURCE,ELF,PROFILE), 'header')
            elif kind == 'request':
                need(pending is None and d['call_sequence']==len(returned)+1, 'request order')
                need(all(type(x) is int and 0<=x<=Q for x in d['arguments']), 'argument domain')
                pending = d
            elif kind == 'returned':
                need(pending is not None and d['call_sequence']==pending['call_sequence'], 'return pairing')
                need(type(d['raw_return']) is int and d['raw_type']=='int', 'raw integer return')
                returned.append((pending,d['raw_return']))
                pending = None
            elif kind == 'terminal':
                need(pending is None and d['outcome']=='scientific_checks_completed', 'terminal')
                s=d['state']
                need(s['durable_records']==count and s['durable_bytes']==size and s['durable_prefix_sha256']==h.hexdigest() and s['last_durable_record_sha256']==previous, 'preterminal ACK')
                need(s['requests']==s['returns_observed']==s['durable_outcomes']==len(returned) and s['exceptions_observed']==0 and s['pending_request'] is None and not s['poisoned'], 'preterminal counters')
                terminal=d
            else:
                raise ValueError('unexpected successful record: '+kind)
            h.update(line)
            previous,size,count=sha(line),size+len(line),count+1
    need(terminal is not None and count==25706 and len(returned)==12852, 'full record count')
    retained=report['native_return_retention']
    need(retained['closed'] is True and retained['poisoned'] is False and retained['pending_request'] is None, 'closed journal')
    need((retained['durable_records'],retained['durable_bytes'],retained['durable_prefix_sha256'],retained['last_durable_record_sha256'])==(count,size,h.hexdigest(),previous), 'whole journal ACK')
    need(all(retained[k]==12852 for k in ('requests','invocations_observed','returns_observed','durable_outcomes')), 'scalar counters')
    need(retained['exceptions_observed']==0 and report['native_calls']==control['native_calls']==12852 and control['journal_records']==25706, 'control counts')
    return _check_pairs(returned,expected,service,report,control,sources,rb,tb,h.hexdigest(),size,count,error,ode_error)


def _check_pairs(returned,expected,service,report,control,sources,rb,tb,journal_sha,size,count,error,ode_error):
    prior,cursors,groups={},{},{}
    counts={'trajectory':0,'frozen_service':0,'torch_comparison':0}
    for offset in range(0,len(returned),2):
        (br,bv),(ar,av)=returned[offset:offset+2]
        need(br['function']=='renewal_b_q24' and ar['function']=='renewal_a_q24' and br['location']==ar['location'], 'pair ABI/location')
        need(len(br['arguments'])==5 and len(ar['arguments'])==3, 'argument shape')
        b,a,db,g,rbias=br['arguments']
        old_a,da,ra=ar['arguments']
        need(a==old_a and db+g+rbias<=Q and da+ra<=Q and db+g<=Q*122//125 and da<=Q*122//125, 'native guards')
        need(bv==(db*b+g*a+rbias*Q+Q//2)//Q and av==(da*a+ra*Q+Q//2)//Q, 'exact integer affine return')
        need(0<=bv<=Q and 0<=av<=Q, 'returned state domain')
        loc=br['location'];kind=loc[0]
        need(kind in counts, 'location kind')
        counts[kind]+=1
        if kind=='trajectory':
            need(len(loc)==4, 'trajectory location shape')
            key,index=json.dumps(loc[:-1]),loc[-1]
            initial=tuple(int(x*Q+.5) for x in loc[2])
            need(expected.pop(json.dumps(loc))==(bv,av), 'trace/raw returned words')
        elif kind=='frozen_service':
            need(len(loc)==2 and 0<=loc[1]<128, 'service location')
            key,index='service:'+str(loc[1]//32),loc[1]%32
            bc,ac=service[2*loc[1]:2*loc[1]+2]
            need(br['arguments']==bc['arguments'] and ar['arguments']==ac['arguments'], 'service inputs')
            need([bv]==bc['expected']['values'] and [av]==ac['expected']['values'], 'service outputs')
            initial=(bc['arguments'][0],ac['arguments'][0])
        else:
            need(len(loc)==3 and loc[1] in ('torch.float32','torch.float64'), 'Torch location')
            key,index='torch:'+loc[1],loc[2]
            initial=(3*Q//8,5*Q//8)
        need(index==cursors.get(key,0) and (b,a)==prior.get(key,initial), 'prior actual solved state/cursor')
        prior[key],cursors[key]=(bv,av),index+1
        groups[key]=groups.get(key,0)+1
    need(not expected and counts=={'trajectory':6144,'frozen_service':128,'torch_comparison':154}, 'complete coverage')
    need(sorted(groups.values())==sorted([512]*12+[32]*4+[77]*2), 'linked sequence lengths')
    return {'schema':'hepta.hcsn.saved-native-return-verification.v1','saved_bytes_verified':True,
            'new_native_invocations':0,'new_model_steps':0,'source_identities_checked':len(sources),
            'requires_external_successful_durable_process_receipt':True,
            'complete_journal_records':count,'native_scalar_returns':len(returned),
            'native_state_transitions':len(returned)//2,'trajectory_group_lengths':groups,
            'channel_counts':counts,'maximum_state_errors_from_saved_bytes':error,
            'rk4_affine_max_error_from_saved_bytes':ode_error,
            'journal':{'sha256':journal_sha,'bytes':size},
            'original_qualification':{'sha256':sha(rb),'bytes':len(rb)},
            'trajectories':{'sha256':sha(tb),'bytes':len(tb)},
            'wall_seconds_from_run_control':control['wall_seconds'],
            'original_source_commit':control['original_source_commit']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',required=True,type=Path)
    parser.add_argument('--run-root',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    need(not args.output.exists(),'verification output exists')
    result=verify(args.source_root,args.run_root)
    with args.output.open('x') as stream:
        json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write('\n')
    print(json.dumps({'saved_bytes_verified':True,'native_scalar_returns':result['native_scalar_returns'],
                      'new_native_invocations':0},sort_keys=True))


if __name__=='__main__':
    main()
