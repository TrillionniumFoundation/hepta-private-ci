"""Bounded inert extraction from the already completed Direct archive.

Never imports the generator, restores a live class, calls a codec, opens a
private target source, or evaluates a training candidate. Root launches once.
"""
from pathlib import Path
from collections import OrderedDict
import argparse, hashlib, io, json, math, os, resource, struct, sys, time, zipfile, zlib

PACKAGE=Path(__file__).resolve().parent.parent
OLD_MF='ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155'
ARCHIVE={'bytes':197206803,'sha256':'2134a4aa4ad26fbdd5e9190495127b04a4e94be462615922f78ce9874a9327b4'}
TERMINAL={'bytes':265652,'sha256':'a1a5956cb995e8a6536603979f46d2f1a8dcaacf7e694e33565c5fe10790f961'}
COUNTS={'archive_full_hash_reads':0,'endpoint_graphs':0,'text_tapes':0,'rows':0,
        'generator_calls':0,'codec_calls':0,'new_target_source_reads':0,'live_restores':0}
START=time.monotonic()
OUTPUT=None
PROGRESS={'phase':'entry'}
OUTPUT_BYTES=0

def gate():
    if time.monotonic()-START>110:raise TimeoutError('Fixed read-only work bound')

def identify(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError('Duplicate JSON field')
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))

def write(name,value):
    global OUTPUT_BYTES
    raw=json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False).encode()+b'\n'
    if OUTPUT_BYTES+len(raw)>8<<20:raise ValueError('8 MiB complete small-output ceiling')
    with (OUTPUT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if (OUTPUT/name).read_bytes()!=raw:raise OSError('Output byte readback')
    OUTPUT_BYTES+=len(raw)
    return {'name':name,**identify(raw)}

def read_descriptor(d,cap=4<<20):
    if set(d)!={'path','bytes','sha256'} or not isinstance(d['path'],str) or not 0<=d['bytes']<=cap:
        raise ValueError('Actual pinned small input descriptor')
    with Path(d['path']).open('rb') as f:raw=f.read(cap+1)
    if identify(raw)!={k:d[k] for k in ('bytes','sha256')}:raise ValueError('Input original identity')
    return raw

def unwrap(raw):
    v=parse(raw)
    if 'content' in v:
        if v.get('isError') is not False:raise ValueError('Original tool error')
        texts=[x['text'] for x in v['content'] if x.get('type')=='text']
        if len(texts)!=1:raise ValueError('One original normal JSON')
        v=parse(texts[0])
    return v

def normal(binding,prefix,job,size):
    st=unwrap(read_descriptor(binding[prefix+'_status']))
    logs=unwrap(read_descriptor(binding[prefix+'_logs']))
    if not(st['job_id']==logs['job_id']==job and st['state']=='succeeded' and st['exit_code']==0
        and st['output_complete'] and st['output_durable'] and not st['automatic_retry']):
        raise ValueError('Actual successful original normal')
    for key,n in [('stdout',size),('stderr',0)]:
        s=logs[key];raw=bytes.fromhex(s['bytes_hex'])
        if not(len(raw)==n==s['next_offset']==s['size'] and s['offset']==0 and s['eof']
            and raw.decode()==s['text'] and st['log_bytes'][key]=={'seen':n,'stored':n}
            and st['log_synced'][key] and not st['log_truncated'][key] and st['log_errors'][key] is None):
            raise ValueError('Complete durable original normal stream')
    result=parse(bytes.fromhex(logs['stdout']['bytes_hex']).decode().splitlines()[-1])
    if result['passed'] is not True:raise ValueError('Original result failed')
    return result

def verify_own_sources(expected):
    raw=(PACKAGE/'SOURCE_MANIFEST.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('New source publication binding')
    mf=parse(raw)
    for n,p in mf['members'].items():
        if identify((PACKAGE/n).read_bytes())!=p:raise ValueError('New source member '+n)
    return {'manifest':identify(raw),'members':mf['members']}

def stream_pin(path):
    n=0;h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for raw in iter(lambda:f.read(1<<20),b''):
            gate();n+=len(raw)
            if n>ARCHIVE['bytes']:raise ValueError('Original archive size exceeded')
            h.update(raw)
    return {'bytes':n,'sha256':h.hexdigest()}

def run(binding):
    before=verify_own_sources(binding['source_manifest_sha256']);write('SOURCE_BEFORE.json',before)
    write('INPUT_BINDING.original.json',binding)
    science=normal(binding,'science','1a2b8ca3700-49c7-99e',695)
    reader=normal(binding,'reader','1a2b8d1841a-49c7-a14',256)
    rr_raw=read_descriptor(binding['reader_result']);rr=parse(rr_raw)
    if (identify(rr_raw)!=reader['result'] or rr['passed'] is not True or rr['archive']!=ARCHIVE
        or rr['source_manifest_sha256']!=OLD_MF or science['archive']!=ARCHIVE
        or rr['selected_full_typed_graphs']!=70):raise ValueError('Actual source/reader/archive bridge')
    a=binding['archive']
    if set(a)!={'path','bytes','sha256'} or {k:a[k] for k in ('bytes','sha256')}!=ARCHIVE:
        raise ValueError('Same immutable original science archive')
    PROGRESS['phase']='full_archive_hash'
    if stream_pin(a['path'])!=ARCHIVE:raise ValueError('Full original archive SHA')
    COUNTS['archive_full_hash_reads']+=1
    # Only these inert dependencies are imported. admitted_classes and
    # restore_live are deliberately never called.
    sys.path.insert(0,str(PACKAGE/'source'/'deps'))
    import numpy as np
    from mm4_typed import GraphView
    from diagnostic_math import diagnose
    cache=OrderedDict();cache_bytes=0;read_members={};read_blobs={}
    results={};raw_pins=[];typed=[]
    with zipfile.ZipFile(a['path']) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)!=10648 or len(set(names))!=len(names):raise ValueError('Original member inventory')
        def member(name,cap=16<<20):
            gate();info=z.getinfo(name)
            if info.file_size>cap or info.is_dir():raise ValueError('Bounded actual member')
            raw=z.read(info)
            if len(raw)!=info.file_size:raise ValueError('Member EOF')
            read_members[name]=identify(raw)
            return raw
        mf_raw=member('frozen_source/SOURCE_MANIFEST.json')
        if hashlib.sha256(mf_raw).hexdigest()!=OLD_MF:raise ValueError('Original source manifest')
        for n,p in parse(mf_raw)['files'].items():
            if identify(member('frozen_source/'+n))!=p:raise ValueError('Original source '+n)
        cp=parse(member('CHECKPOINTS.json'))
        definition_raw=member('TERMINAL_DEFINITION.json')
        if identify(definition_raw)!=TERMINAL:raise ValueError('Same retained terminal definition')
        definition=parse(definition_raw);bindings=definition['bindings']
        if len(bindings)!=2:raise ValueError('Two previously exposed rows')
        index=parse(member('evidence/INDEX.json'))
        selected=[x for x in index['entries'] if x['label']=='mm4.direct.complete_endpoint_return_before_checks']
        if len(selected)!=2:raise ValueError('Exactly before and after endpoint returns')
        saved_arrays={}
        for phase in ('before','after'):
            raw=member(cp[phase]['file'])
            if identify(raw)!={k:cp[phase][k] for k in ('bytes','sha256')}:raise ValueError('Existing checkpoint bytes')
            with zipfile.ZipFile(io.BytesIO(raw)) as nz:
                for key in ('T_weight','T_bias'):
                    b=nz.read(key+'.npy')
                    if b[:8]!=b'\x93NUMPY\x01\x00':raise ValueError('Saved NPY version')
                    import ast
                    n=struct.unpack('<H',b[8:10])[0];hd=ast.literal_eval(b[10:10+n].decode().strip());words=b[10+n:]
                    if hd['descr']!='<f8' or hd['fortran_order']:raise ValueError('Saved T layout')
                    saved_arrays[phase,key]=(tuple(hd['shape']),words)

        def blob(p):
            nonlocal cache_bytes
            gate();h=p['sha256']
            if h in cache:cache.move_to_end(h);return cache[h]
            if not 0<=p['bytes']<=16<<20:raise ValueError('Original CAS bound')
            b=member('evidence/blobs/'+h+'.zlib',20<<20)
            if identify(b)!=p['compressed']:raise ValueError('Compressed CAS identity')
            dec=zlib.decompressobj();raw=dec.decompress(b,p['bytes']+1)
            if not dec.eof or dec.unused_data or dec.unconsumed_tail or identify(raw)!={k:p[k] for k in ('bytes','sha256')}:
                raise ValueError('Complete bounded CAS decompression')
            read_blobs[h]={'bytes':p['bytes'],'compressed':p['compressed']};cache[h]=raw;cache_bytes+=len(raw)
            while cache_bytes>32<<20 and len(cache)>1:
                _,v=cache.popitem(last=False);cache_bytes-=len(v)
            return raw
        def part(p):
            d=parse(blob(p))
            return {'schema':d['schema'],'logical_id':d['logical_id'],'part':d['part'],
                'nodes_jsonl':blob(d['nodes_jsonl']),
                'arrays':tuple(np.frombuffer(blob(x['raw']),dtype=x['dtype']).reshape(x['shape']) for x in d['arrays']),
                'byte_values':tuple(blob(x) for x in d['byte_values'])}
        def field(view,cell,name):
            n=view.node(cell['ref'])
            if n['kind'] not in ('dict','class'):raise TypeError('Saved named field')
            pairs=n['items'] if n['kind']=='dict' else n['fields'];a=[v for k,v in pairs if k==name]
            if len(a)!=1:raise ValueError('Unique saved field '+name)
            return a[0]
        def path(view,cell,*names):
            for name in names:cell=field(view,cell,name)
            return cell
        def value(view,cell,*names):return view.materialize(path(view,cell,*names))
        def sequence(view,cell,count):
            node=view.node(cell['ref'])
            if node['kind']!='tuple' or len(node['items'])!=count:raise ValueError('Exact tuple length')
            return node['items']
        def mapping_value(view,cell,key):
            node=view.node(cell['ref'])
            if node['kind']!='dict':raise ValueError('Actual frame mapping')
            found=[v for k,v in node['items'] if view.materialize(k)==key]
            if len(found)!=1:raise ValueError('Exactly one static15 frame')
            return found[0]
        def array(view,cell,shape):
            x=view.materialize(cell)
            if type(x) is not np.ndarray or x.dtype.str!='<f8' or x.shape!=shape or not np.isfinite(x).all():
                raise ValueError('Actual finite array shape')
            return x
        def apin(x):return {'dtype':x.dtype.str,'shape':list(x.shape),**identify(x.tobytes(order='C'))}

        for phase,entry_pin in zip(('before','after'),selected):
            PROGRESS.update(phase='typed_endpoint',endpoint=phase,entry=entry_pin['name'])
            eraw=member('evidence/entries/'+entry_pin['name'])
            if identify(eraw)!={k:entry_pin[k] for k in ('bytes','sha256')}:raise ValueError('Actual complete capture bytes')
            entry=parse(eraw)
            if entry['label']!=entry_pin['label']:raise ValueError('Entry label identity')
            graph=entry['graph'];graph['parts']=tuple(graph['parts']);view=GraphView(graph,part)
            try:
                checked=view.validate();COUNTS['endpoint_graphs']+=1
                typed.append({'phase':phase,'entry':entry_pin,'logical_id':graph['logical_id'],
                              'manifest_node_lines_sha256':graph['node_lines_sha256'],'validation':checked})
                rowcells=sequence(view,field(view,graph['root'],'rows'),2)
                for i,row in enumerate(rowcells):
                    PROGRESS.update(phase='text_projection',endpoint=phase,row=i)
                    write('REQUEST_'+phase+'_'+str(i)+'.json',dict(PROGRESS))
                    packet=value(view,row,'packet','identity');common=field(view,row,'common_static')
                    root=field(view,row,'root');steps=sequence(view,field(view,common,'steps'),4)
                    tape=field(view,steps[0],'actuator_tape');bt=field(view,tape,'text_tape')
                    f=array(view,field(view,bt,'features'),(16,))
                    orig=array(view,field(view,bt,'original_text'),(64,257));out=array(view,field(view,bt,'text_output'),(64,257))
                    positions=value(view,bt,'selected_positions');labels=tuple(bindings[i]['text_labels'])
                    if type(positions) is not tuple or len(positions)!=4:raise ValueError('Actual four selected slots')
                    selected_original=orig[list(positions),33:127];selected_output=out[list(positions),33:127]
                    beta=value(view,bt,'owner','beta');owner_id=value(view,tape,'owner','identity')
                    projection={'schema':'ndu.Direct.saved-text-projection.v1','phase':phase,'row':i,
                        'entry':entry_pin,'packet_identity':packet,'actuator_identity':owner_id,
                        'tape_identity':value(view,bt,'identity'),'text_owner_identity':value(view,bt,'owner','identity'),
                        'composed_identity':value(view,bt,'composed_identity'),'state_identity':value(view,bt,'state_identity'),
                        'selected_positions':list(positions),'labels':list(labels),'predicted_ascii':list(value(view,bt,'predicted_ascii')),
                        'features_words':f.tobytes().hex(),'beta_word':struct.pack('<d',beta).hex(),
                        'original_selected_words':selected_original.tobytes().hex(),
                        'output_selected_words':selected_output.tobytes().hex(),
                        'affine_words':array(view,field(view,bt,'affine'),(4,94)).tobytes().hex(),
                        'scaled_words':array(view,field(view,bt,'scaled'),(4,94)).tobytes().hex(),
                        'complete_array_pins':{'features':apin(f),'original_text':apin(orig),'text_output':apin(out)},
                        'label_source':'Same archived TERMINAL_DEFINITION; no target source opened.'}
                    raw_pins.append(write('RAW_'+phase+'_'+str(i)+'.json',projection))
                    # Raw retained projection is saved before its cross-binding assertions.
                    if not(packet==bindings[i]['packet_identity']==value(view,bt,'packet_identity') and
                        positions==tuple(bindings[i]['text_positions']) and owner_id==cp[phase]['actuator_identity']
                        and value(view,tape,'modality')==0 and value(view,steps[0],'kind')=='direct'
                        and value(view,steps[0],'action')==1):raise ValueError('Saved row/owner/slot binding')
                    root_ct=field(view,root,'composed_tape')
                    root_f=array(view,path(view,root_ct,'head_tape','features'),(1,16))
                    root_outputs=sequence(view,path(view,root_ct,'head_tape','outputs'),4)
                    root_text=array(view,root_outputs[0],(1,64,257))
                    if f.tobytes()!=root_f[0].tobytes() or orig.tobytes()!=root_text[0].tobytes():raise ValueError('Frozen actual root words')
                    for key,fieldname,shape in [('T_weight','weight',(4,94,16)),('T_bias','bias',(4,94))]:
                        x=array(view,path(view,bt,'owner',fieldname),shape)
                        if saved_arrays[phase,key]!=(shape,x.tobytes()):raise ValueError('Saved T owner/NPZ words')
                        if np.any(np.abs(x)>4):raise ValueError('Original T parameter box')
                    static=mapping_value(view,field(view,row,'frames'),('static',15))
                    static_rows=sequence(view,path(view,static,'output','rows'),4)
                    static_text=array(view,static_rows[0],(64,257))
                    if out.tobytes()!=static_text.tobytes():raise ValueError('Actual static15 text equals T output')
                    if phase=='before' and value(view,static,'output','identity')!=bindings[i]['baseline_output_identity']:
                        raise ValueError('Same original supervised baseline output')
                    emitted=mapping_value(view,field(view,row,'emitted'),('static',15))
                    decoded_cells=sequence(view,path(view,emitted,'emitted','decoded'),4)
                    decoded=view.materialize(decoded_cells[0])
                    if decoded[0] is not True or tuple(decoded[1][j] for j in positions)!=tuple(projection['predicted_ascii']):
                        raise ValueError('Already returned codec ASCII, without decoder replay')
                    results[phase,i]=projection;COUNTS['text_tapes']+=1
            finally:view.close();cache.clear();cache_bytes=0
        diagnostics=[]
        for i in range(2):
            PROGRESS.update(phase='saved_word_margin',row=i)
            result=diagnose(results['before',i],results['after',i])
            diagnostics.append(write('DIAGNOSTIC_'+str(i)+'.json',result));COUNTS['rows']+=1
        after=verify_own_sources(binding['source_manifest_sha256'])
        if after!=before:raise ValueError('New source-after differs')
        write('SOURCE_AFTER.json',after)
        write('READ_IDENTITIES.json',{'archive':ARCHIVE,'members_read':read_members,'blobs_read':read_blobs,
            'full_archive_SHA_verified':True,'all_member_CRC_revalidation_claimed':False,
            'selected_endpoint_graphs_full_typed':typed})
        return {'schema':'ndu.Direct.saved-text-boundary.result.v1','passed':True,'source_manifest_sha256':binding['source_manifest_sha256'],
            'old_scientific_source_manifest':OLD_MF,'archive':ARCHIVE,'counts':COUNTS,
            'raw_projection_pins':raw_pins,'diagnostic_pins':diagnostics,'elapsed_seconds':time.monotonic()-START,
            'no_training_or_new_target_read':True,'no_new_scientific_forward':True,
            'per_row_reachability_upper_not_shared_feasibility':True}

def main(args):
    global OUTPUT
    OUTPUT=Path(args.output);OUTPUT.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30));resource.setrlimit(resource.RLIMIT_CPU,(90,100))
    error=None
    try:
        binding=parse(Path(args.binding).read_bytes())
        if binding.get('schema')!='ndu.Direct.text-boundary.binding.v1':raise ValueError('New actual binding schema')
        result=run(binding)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc)}
        result={'schema':'ndu.Direct.saved-text-boundary.result.v1','passed':False,'error':error,
                'prefix':dict(PROGRESS),'counts':dict(COUNTS),'elapsed_seconds':time.monotonic()-START}
    result_pin=write('RESULT.json',result)
    print(json.dumps({'passed':result['passed'],'result':result_pin,'error':error},sort_keys=True))
    return 0 if result['passed'] else 1

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--binding',required=True);p.add_argument('--output',required=True)
    raise SystemExit(main(p.parse_args()))
