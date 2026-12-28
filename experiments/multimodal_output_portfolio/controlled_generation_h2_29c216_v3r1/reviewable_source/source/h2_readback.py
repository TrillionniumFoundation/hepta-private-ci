"""Inert complete typed/NPZ/native/payload readback, with no live restoration."""
from pathlib import Path
import io as byteio
import json,re
import numpy as np
import h2_io as io
import h2_qualification_contract as Q
from hl_retention import RetainedView
from hl_io import public as project
from h2_retention import successful_counts

def _fields(graph,cell=None):
    cell=graph.manifest['root'] if cell is None else cell
    if type(cell) is not dict or set(cell)!={'ref'}:raise ValueError('Explicit retained dictionary reference')
    node=graph.node(cell['ref'])
    if node['kind']!='dict':raise ValueError('Explicit retained dictionary')
    result={}
    for key,value in node['items']:
        k=graph.materialize(key,max_nodes=4096)
        if type(k) is not str or k in result:raise ValueError('Unique named retained field')
        result[k]=value
    return result

def _small(graph,fields,key):return graph.materialize(fields[key],max_nodes=4096)

def whole(math_root,run_identity,index_pin,journal,*,successful_math):
    root=Path(math_root);evidence=root/'evidence'
    raw=io.read_file(evidence/'INDEX.json',Q.FILE_CAP,index_pin);index=json.loads(raw)
    if (index.get('schema')!='ndu.H2.complete-retention.v3' or index['run_identity']!=run_identity or
        type(index['entries']) is not list or len(index['entries'])>Q.MAX_ENTRIES or
        type(index['blobs']) is not dict):raise ValueError('Complete actual bounded retention index')
    view=RetainedView(evidence,index['blobs']);registered={'INDEX.json'};raw_bytes=0;disk_bytes=0
    for digest,p in sorted(index['blobs'].items()):
        if io.digest(digest)!=p['sha256']:raise ValueError('Exact CAS digest key')
        data=view.raw(p);raw_bytes+=len(data);disk_bytes+=p['compressed']['bytes']
        journal.put({'kind':'complete_blob','sha256':digest,'bytes':len(data),'compressed':p['compressed']})
        if raw_bytes>Q.RAW_CAP:raise ValueError('Whole unique raw cap')
        del data;registered.add('blobs/'+digest+'.zlib')
    c={'logical_captures':0,'recorder_by_phase':{},'terminal_provider_returns':0,'raw_CE_returns':0,
        'hard_bundles':0,'hard_payloads':0,'native_commands':dict.fromkeys(('HELLO','LINEARIZE','VJP','QUIT'),0),
        'native_returns':dict.fromkeys(('HELLO','LINEARIZE','VJP','QUIT'),0),'native_operations':{},
        'native_terminal':None,'native_start_phases':[],'native_wire_bytes_returned':0}
    arrays={};npz_returns={};actual_result=None;rows=[];payloads=[];nodes={};decisions={};roots={}
    requests={};returned=set();handles=set()
    for number,entry in enumerate(index['entries'],1):
        if (entry['sequence']!=number or entry['name']!='%06d.json'%number or
            type(entry['label']) is not str or type(entry['phase']) is not str):
            raise ValueError('Complete ordered logical capture sequence')
        saved,graph=view.graph(entry);label=entry['label'];phase=entry['phase']
        try:
            if saved['run_identity']!=run_identity:raise ValueError('Same actual run')
            result=graph.validate();journal.put({'kind':'complete_graph','entry':entry,'returned':result})
            if result.get('passed') is not True:raise ValueError('Whole graph/alias/word validation')
            if label.endswith((':request',':return')):
                c['recorder_by_phase'].setdefault(phase,{'request':0,'return':0})[label.rsplit(':',1)[1]]+=1
            if label.endswith('.terminal.return'):c['terminal_provider_returns']+=1
            if label.endswith(('.action_CE.raw.return','.action_CE.zero.return','.context_CE.raw.return','.context_CE.zero.return')):
                c['raw_CE_returns']+=1
            if label=='native_original':
                value=graph.materialize();op=value['operation'];c['native_operations'][op]=c['native_operations'].get(op,0)+1
                if op=='native_numeric':
                    if value['phase'] not in ('request','returned'):raise ValueError('Original native phase')
                    table=c['native_commands'] if value['phase']=='request' else c['native_returns']
                    table[value['command']]+=1;wire=bytes.fromhex(value['raw_hex'])
                    if not wire.endswith(b'\n') or len(wire)>2048:raise ValueError('Original native full LF word')
                    if value['phase']=='returned':
                        if io.sha(wire)!=value['return_sha256']:raise ValueError('Full native returned bytes SHA')
                        c['native_wire_bytes_returned']+=len(wire)
                        words=wire[:-1].decode('ascii').split('\t');seq=value['sequence'];request=requests.get(seq)
                        if (request is None or seq in returned or words[:4]!=['OK',str(seq),value['command'],request['sha256']]
                            or words[-1]!='DENY_ALL'):raise ValueError('Native return to exact original request')
                        if value['command']=='LINEARIZE':
                            if len(words)!=22 or words[4]!=str(seq):raise ValueError('Original primal handle')
                            handles.add(seq)
                        if value['command']=='VJP' and (len(words)!=17 or int(words[4])!=int(request['words'][2])):
                            raise ValueError('Original VJP same primal')
                        returned.add(seq)
                    else:
                        if io.sha(wire[:-1])!=value['request_sha256']:raise ValueError('Native request digest excludes LF')
                        words=wire[:-1].decode('ascii').split('\t');seq=value['sequence']
                        if seq!=len(requests)+1 or words[:2]!=[value['command'],str(seq)]:
                            raise ValueError('Original complete native sequence')
                        if value['command']=='VJP' and int(words[2]) not in handles:raise ValueError('VJP issued after its primal')
                        requests[seq]={'sha256':value['request_sha256'],'words':words}
                elif op=='native_worker_start':c['native_start_phases'].append(value['phase'])
                elif op=='native_worker_terminal':
                    if c['native_terminal'] is not None:raise ValueError('One terminal native return')
                    c['native_terminal']=value
            elif label=='h2.complete_hard_output':
                value=graph.materialize();body=value['emitted']['payloads']
                if (not phase.startswith('center_row') or type(body) is not tuple or len(body)!=4 or
                    value['target_accesses']!=0 or value['emitted']['target_accesses']!=0 or
                    any(type(x) is not bytes or len(x)>32768 for x in body)):
                    raise ValueError('Only complete target-free center output bytes')
                c['hard_bundles']+=1;c['hard_payloads']+=4
                payloads.append({'entry':entry,'node_identity':value['node_identity'],
                    'output_identity':value['output_identity'],'path':value['path'],
                    'observation_identity':value['emitted']['observation_identity'],
                    'payloads':tuple(io.pin(x) for x in body)})
            elif label=='h2.complete_row_index':
                value=graph.materialize();rows.append({'entry':entry,'index':value})
            elif label=='h2.complete_node':
                f=_fields(graph);rf=_fields(graph,f['raw'])
                nodes[number]={'entry':entry,**{key:_small(graph,f,key) for key in
                    ('identity','path','parent_identity','packet_identity','base_identity','actuator_identity')},
                    'output_identity':_small(graph,rf,'identity')}
            elif label=='h2.complete_decision':
                f=_fields(graph);cf=_fields(graph,f['critic']);pf=_fields(graph,f['policy'])
                decisions[number]={'entry':entry,'path':_small(graph,f,'path'),
                    'node_identity':_small(graph,f,'node_identity'),
                    'critic':_small(graph,cf,'identity'),'policy':_small(graph,pf,'identity')}
            elif label=='h2.complete_root_bundle':roots[number]=entry
            elif label.endswith('.npz.request'):
                value=graph.materialize();name=value['name']+'.npz'
                if name in arrays:raise ValueError('One original NPZ array request')
                arrays[name]=value['arrays']
            elif label.endswith('.npz.original_return'):
                value=graph.materialize();name=Path(value['path']).name
                if Path(value['path'])!=root/name or name in npz_returns:raise ValueError('Same actual create-only NPZ')
                npz_returns[name]=value
            elif label=='H2.COMPLETE_RESULT':
                if actual_result is not None:raise ValueError('One complete qualification result')
                actual_result=graph.materialize()
        except BaseException as exc:
            journal.put({'kind':'graph_failed_prefix','entry':entry,'error':{'type':type(exc).__name__,'message':str(exc)}})
            raise
        finally:graph.close()
        registered.add('entries/'+entry['name']);disk_bytes+=entry['bytes'];c['logical_captures']+=1
    for item in index['comparisons']:
        if re.fullmatch(r'comparisons/[0-9]{6}\.json',item['name']) is None or item['name'] in registered:
            raise ValueError('Unique complete comparison record')
        data=io.read_file(evidence/item['name'],Q.FILE_CAP,item);report=json.loads(data)
        journal.put({'kind':'saved_original_comparison','record':item,'returned':report})
        if successful_math and report.get('passed') is not True:raise ValueError('Original live word comparisons must pass')
        registered.add(item['name']);disk_bytes+=len(data)
    actual=set()
    for p in evidence.rglob('*'):
        if p.is_symlink():raise ValueError('No evidence symlink')
        if p.is_file():actual.add(p.relative_to(evidence).as_posix())
    if actual!=registered or len(registered)>Q.EVIDENCE_FILES:raise ValueError('No omitted or unindexed evidence')
    if (raw_bytes!=index['counts']['raw_unique_bytes'] or disk_bytes!=index['counts']['disk_bytes_before_index'] or
        len(registered)!=index['counts']['files_before_index']+1):raise ValueError('Complete evidence byte/file accounting')
    for name,value in c.items():
        if project(value)!=index['counts'][name]:raise ValueError('Independent recount: '+name)
    for name,values in arrays.items():
        if name not in npz_returns:raise ValueError('Original complete NPZ return missing')
        raw=io.read_file(root/name,2*1024**2,npz_returns[name])
        with np.load(byteio.BytesIO(raw),allow_pickle=False,max_header_size=65536) as saved:
            if set(saved.files)!=set(values):raise ValueError('Same full parameter/cotangent NPZ arrays')
            for key,a in values.items():
                b=saved[key]
                if a.shape!=b.shape or a.dtype!=b.dtype or a.tobytes()!=b.tobytes():raise ValueError('Every NPZ word retained')
        journal.put({'kind':'whole_npz_words','name':name,'pin':io.pin(raw),'arrays':len(values)})
    if set(npz_returns)!=set(arrays):raise ValueError('No unmatched original NPZ returns')
    emitted={item['entry']['sequence']:item for item in payloads}
    first=tuple(((m,s),) for m in range(4) for s in (-1,1));paths=((),)+first+tuple(p+((m,s),) for p in first for m in range(4) for s in (-1,1))
    def match(receipt,entry,phase):
        if (receipt['durable'] is not True or receipt['sequence']!=entry['sequence'] or
            receipt['sha256']!=entry['sha256'] or receipt['run_identity']!=run_identity or
            receipt['phase_id']!=phase or entry['phase']!=phase):raise ValueError('Exact durable component reference')
    for item in rows:
        ix=item['index'];phase=item['entry']['phase'];ids={}
        if tuple(row[0] for row in ix['nodes'])!=paths:raise ValueError('All73 original paths')
        for path,identity,receipt in ix['nodes']:
            n=nodes[receipt['sequence']];match(receipt,n['entry'],phase)
            if (n['path']!=path or n['identity']!=identity or n['packet_identity']!=ix['packet_identity'] or
                n['base_identity']!=ix['base_identity'] or n['actuator_identity']!=ix['actuator_identity']):
                raise ValueError('Same actual row/node/output owner')
            ids[path]=n
        for path,n in ids.items():
            if n['parent_identity']!=(None if not path else ids[path[:-1]]['identity']):raise ValueError('True parent identity chain')
        if tuple(row[0] for row in ix['decisions'])!=((),)+first:raise ValueError('All9 actual decisions')
        for path,critic,policy,receipt in ix['decisions']:
            d=decisions[receipt['sequence']];match(receipt,d['entry'],phase)
            if (path,critic,policy,ids[path]['identity'])!=(d['path'],d['critic'],d['policy'],d['node_identity']):
                raise ValueError('Same retained current decision')
        receipt=ix['root_bundle_reference'];match(receipt,roots[receipt['sequence']],phase)
        if ix['hard_emission_requested']:
            if tuple(row[0] for row in ix['emissions'])!=paths:raise ValueError('All73 complete hard outputs')
            for path,receipt in ix['emissions']:
                p=emitted[receipt['sequence']];match(receipt,p['entry'],phase)
                if p['node_identity']!=ids[path]['identity'] or p['output_identity']!=ids[path]['output_identity'] or p['path']!=path:
                    raise ValueError('Exact current output was serialized')
        elif ix['emissions']:raise ValueError('FD no extra hard codec outputs')
    if set(requests)!=returned:raise ValueError('Complete native request/return closure')
    checks=successful_counts(c)
    if successful_math:
        if actual_result is None or project(actual_result)!=io.read_json(root/'RESULT.json',Q.META_CAP):
            raise ValueError('Typed original complete RESULT and explicit public projection')
        if actual_result['passed'] is not True or not all(actual_result['checks'].values()) or not all(checks.values()):
            raise ValueError('Complete fixed successful qualification, no failure relabeling')
        if len(rows)!=10 or len(arrays)!=4 or len(nodes)!=730 or len(decisions)!=90 or len(roots)!=10:
            raise ValueError('Five actual N2 whole graph/parameter closure')
    journal.put({'kind':'complete_recount','counts':c,'checks':checks,'successful_math_required':successful_math})
    return {'index':io.pin(io.read_file(evidence/'INDEX.json',Q.FILE_CAP)),
        'counts':c,'checks':checks,'payloads':payloads,'row_indexes':rows,
        'all_typed_returns_and_words_read':True,'all_original_NPZ_words_read':True,
        'candidate_imports_or_live_restore':0,'new_model_codec_score_target_native_calls':0}
