"""Whole typed readback and pre-target payload closure; no scientific replay."""
from collections import Counter
import hashlib,os
from pathlib import Path
from n4_return_pack import FILE,RecordReader,admit_group_checkpoint,scan_log
from n4_return_reader import _expand_capture,_index
from a72g_typed import decode_capture,ImmutableNPYCache
from mm4_typed import GraphView,GRAPH_SCHEMA

def capture_pin(target):
    f=target['frame']
    return {'name':target['name'],'frame_sequence':target['frame_sequence'],
        'capture_sequence':target['capture_sequence'],
        'manifest_sha256':f['manifest_sha256'],'frame_sha256':f['sha256']}

def token(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)

class Session:
    """One immutable journal prefix/index; each part has bounded lifetime."""
    def __init__(self,root,*,marker=None,marker_pin=None):
        self.root=Path(root);self.closed=False;self.reader=None
        if marker is None:self.index=_index(self.root)
        else:
            groups=admit_group_checkpoint(marker)
            index=scan_log(self.root/FILE,acknowledged_groups=groups);f=marker['frontier']
            if (index['bytes']!=marker['file']['bytes'] or index['sha256']!=marker['file']['sha256']
                or index['frame_count']!=f['durable_frames']
                or index['last_frame_sha256']!=f['last_durable_frame_sha256']
                or len(index['captures'])!=marker['captures_durable']
                or len(index['events'])!=marker['events_durable'] or marker_pin is None):
                raise ValueError('Actual acknowledged immutable prefix')
            index['durability_checkpoint']=dict(marker_pin,schema=marker['schema']);self.index=index
        self.reader=RecordReader(self.index['path']);self.original_stat=token(os.fstat(self.reader.fd))
        self.loads=self.cache_appearances=self.cache_hits=self.max_cache_bytes=0

    def load(self,pin):
        if self.closed or type(pin) is not dict:raise ValueError('Open exact capture read')
        target=self.index['captures'].get(pin.get('name'))
        if target is None or capture_pin(target)!=pin:raise ValueError('Whole capture identity')
        cache=ImmutableNPYCache();cap=value=None
        try:
            cap=_expand_capture(target,self.index,self.reader)
            value=decode_capture(cap,actual_actor24_classes=False,array_cache=cache)
            self.loads+=1;return value
        finally:
            report=cache.close();self.cache_appearances+=report['array_appearances']
            self.cache_hits+=report['cache_hits'];self.max_cache_bytes=max(self.max_cache_bytes,report['unique_NPY_bytes'])
            # A returned view holds only immutable backing bytes. GraphView
            # bounds these values to two parts and releases them on close.
            cap=None;value=None

    def view(self,entry):
        envelope=self.load(entry['capture'])
        if (type(envelope) is not dict or set(envelope)!={'schema','sequence','label','role','graph'}
            or envelope['schema']!='ndu.modal4.logical-return.v1'
            or envelope['sequence']!=entry['sequence'] or envelope['label']!=entry['label']
            or envelope['role']!=entry['role'] or envelope['graph']['schema']!=GRAPH_SCHEMA
            or envelope['graph']['logical_id']!=entry['sequence']):
            raise ValueError('Complete logical return envelope')
        if tuple(p['capture'] for p in envelope['graph']['parts'])!=tuple(entry['parts']):
            raise ValueError('Exactly all original logical parts')
        return GraphView(envelope['graph'],self.load)

    def close(self):
        if self.closed:return
        self.closed=True
        if self.reader is not None:
            try:
                if token(os.fstat(self.reader.fd))!=self.original_stat:
                    raise ValueError('Journal changed during readback')
            finally:self.reader.close();self.reader=None

def receipt_matches(receipt,entry,phase_id):
    return (type(receipt) is dict and receipt.get('durable') is True
        and receipt.get('phase_id')==phase_id and receipt.get('sequence')==entry['sequence']
        and receipt.get('sha256')==entry['capture']['manifest_sha256']
        and receipt.get('capture')==entry['capture']['name']
        and receipt.get('physical_frame')==entry['capture']['frame_sequence']
        and entry['data_durable'] and entry['ack_returned'])

def verify_payload_seal(session,entries,seal,*,phase_id,kind,admission):
    """Read ALL actual pre-target payload bytes, not merely descriptors."""
    bundles,payloads=(48,192) if kind=='full' else (32,128)
    if (kind not in ('full','direct') or type(seal) is not dict
        or seal.get('schema')!=('ndu.modal4.cohort-generation-seal.v1' if kind=='full'
                                else 'ndu.modal4.direct.cohort-generation-seal.v1')
        or seal.get('bundles')!=bundles or seal.get('payloads')!=payloads
        or seal.get('target_reader_called') is not False
        or seal.get('cohort_identity')!=admission['cohort_identity']
        or type(seal.get('rows')) is not tuple or len(seal['rows'])!=2):
        raise ValueError('Fixed complete generation before target callback')
    by_id={x['sequence']:x for x in entries};seen=set();observations=[];pins=[]
    expected_keys=tuple(('static',m) for m in range(16))
    if kind=='full':expected_keys+=tuple(('paid',m,s) for m in range(4) for s in (-1,1))
    for row in seal['rows']:
        meta=row['metadata'];observations.append(meta['packet_identity'])
        if (meta['source_manifest_sha256']!=admission['actuator_source_manifest_sha256']
            or meta['base_identity']!=admission['base_identity']
            or meta['actuator_identity']!=admission['actuator_identity']
            or meta['bundles']!=bundles//2 or meta['payload_count']!=payloads//2
            or meta['target_reads']!=0
            or tuple(k for k,_ in meta['frame_identities'])!=expected_keys
            or len(meta['complete_return_receipts'])!=bundles//2 or len(meta['payloads'])!=payloads//2):
            raise ValueError('Frozen same-owner/visible-cohort generation metadata')
        if kind=='full' and (meta['kernel_identity']!=admission['kernel_identity']
                            or meta['critic_owner_identity']!=admission['critic_identity']):
            raise ValueError('Actual kernel/visible controller binding')
        expected=[]
        for (key,frame_id),receipt in zip(meta['frame_identities'],meta['complete_return_receipts']):
            entry=by_id.get(receipt.get('sequence'))
            if (entry is None or entry['label']!='modal.complete_hard_output_return'
                or not receipt_matches(receipt,entry,phase_id) or entry['sequence'] in seen):
                raise ValueError('One durable original emission per bundle')
            seen.add(entry['sequence']);view=session.view(entry);value=None
            try:
                validation=view.validate();value=view.materialize()
                if (value['frame_identity']!=frame_id or value['target_release_authorized'] is not False
                    or value['automatic_adoption'] is not False
                    or value['emitted']['observation_identity']!=meta['packet_identity']
                    or type(value['emitted']['payloads']) is not tuple
                    or len(value['emitted']['payloads'])!=4):
                    raise ValueError('Actual complete hard return ABI')
                for modality,raw in enumerate(value['emitted']['payloads']):
                    if type(raw) is not bytes:raise TypeError('Original hard payload bytes')
                    expected.append({'key':key,'mode':modality,'bytes':len(raw),
                        'sha256':hashlib.sha256(raw).hexdigest()})
                pins.append({'logical_sequence':entry['sequence'],'capture':entry['capture'],
                    'frame_identity':frame_id,'output_identity':value['output_identity'],
                    'typed_readback':validation})
            finally:value=None;view.close()
        if tuple(expected)!=meta['payloads']:raise ValueError('Full actual payloads differ from closure')
    if tuple(observations)!=tuple(admission['observation_identities']) or len(set(observations))!=2:
        raise ValueError('Fixed distinct observations and order')
    emissions={x['sequence'] for x in entries if x['label']=='modal.complete_hard_output_return'}
    if seen!=emissions or len(seen)!=bundles:raise ValueError('Omitted or duplicate pre-target bundles')
    return {'schema':'ndu.modal4.actual-payload-seal.v1','verified':True,'phase_id':phase_id,
        'kind':kind,'bundles':bundles,'payloads':payloads,'full_original_payloads_read':payloads,
        'journal_prefix':{'bytes':session.index['bytes'],'sha256':session.index['sha256']},
        'observations':observations,'returns':pins,'target_reader_entered':False,
        'normal_process_and_source_success_still_required':True}

def read_all(root,entries,*,phase_id,kind,ledger,expected_named,expected_work,
             payload_seal,complete_comparison,split_role=None,saved_generation=None):
    """Every logical part and every typed node, under one successful close."""
    if type(entries) is not tuple or any(x['sequence']!=i+1 for i,x in enumerate(entries)):
        raise ValueError('Contiguous complete logical return index')
    if any(not x['recorded'] or not x['data_durable'] or not x['ack_returned'] for x in entries):
        raise ValueError('Recorded/data-ACK/caller-ACK must converge for success')
    session=Session(root);rows=[];roles=Counter();native=[];requests={};request_values={};returns={};used=set()
    try:
        for entry in entries:
            names=(entry['capture']['name'],)+tuple(p['name'] for p in entry['parts'])
            if any(name in used for name in names):raise ValueError('Physical part belongs to one logical return')
            used.update(names);view=session.view(entry);value=None
            try:
                stats=view.validate();roles[entry['role']]+=1
                row={'sequence':entry['sequence'],'label':entry['label'],'role':entry['role'],
                    'capture':entry['capture'],'parts':len(entry['parts']),'typed_readback':stats}
                if entry['role']=='request':
                    # Small selected fields; request args may be a large graph.
                    rootrow=view.node(view.manifest['root']['ref'])
                    if rootrow['kind']!='dict':raise ValueError('Actual request mapping')
                    fields={}
                    for k,c in rootrow['items']:
                        key=view.materialize(k)
                        if type(key) is not str or key in fields:raise ValueError('Exact original request keys')
                        fields[key]=view.materialize(c) if key in ('id','work','reserved') else None
                    if set(fields)!={'id','args','kwargs','work','reserved'}:raise ValueError('All original request fields')
                    rid=fields['id']
                    if type(rid) is not int or rid in requests:raise ValueError('Unique original call id')
                    if entry['call_id']!=rid:raise ValueError('Request id and logical index differ')
                    requests[rid]=entry;request_values[rid]=fields
                elif entry['role']=='return':
                    rid=entry['call_id']
                    if type(rid) is not int or rid in returns:raise ValueError('One actual return per call')
                    returns[rid]=entry
                elif entry['role']=='native':
                    value=view.materialize();native.append(value)
                rows.append(row)
            finally:value=None;view.close()
        if used!=set(session.index['captures']) or session.index['events']:
            raise ValueError('Every physical capture belongs to the closed logical index; no hidden events')
        if (type(ledger) is not dict or ledger.get('failed') is not False
            or len(ledger['rows'])!=expected_named or len(requests)!=expected_named or len(returns)!=expected_named
            or set(requests)!=set(range(1,expected_named+1)) or set(returns)!=set(requests)
            or ledger['reserved']!=expected_work or ledger['returned_work']!=expected_work):
            raise ValueError('Exact named calls, returned work and recorded/durable work')
        accumulated={k:0 for k in expected_work}
        for ordinal,row in enumerate(ledger['rows'],1):
            rid=row['id'];rq,rt=requests[rid],returns[rid]
            if (rid!=ordinal or not all(row.get(k) is True for k in ('reservation_accepted','request_retained',
                    'operator_entered','returned','return_retained'))
                or rq['label']!=row['label']+':request' or rt['label']!=row['label']+':return'
                or not rq['sequence']<rt['sequence']
                or not receipt_matches(row['request_receipt'],rq,phase_id)
                or not receipt_matches(row['return_receipt'],rt,phase_id)):
                raise ValueError('Exact per-call original request/return/ACK linkage')
            if (type(row.get('work')) is not dict or set(row['work'])!=set(expected_work)
                or any(type(v) is not int or v<0 for v in row['work'].values())):
                raise ValueError('Each actual original resource reservation')
            for k,v in row['work'].items():accumulated[k]+=v
            if request_values[rid]['work']!=row['work'] or request_values[rid]['reserved']!=accumulated:
                raise ValueError('Original request words independently reproduce every work reservation')
        if accumulated!=expected_work:raise ValueError('Exact sum of all actual named-call work')
        if kind=='training' and phase_id in ('inputs','targets','training','summary'):
            plan={'inputs':(74,2),'targets':(22,3),'training':(59,51),'summary':(1,1)}
            if (expected_named,roles['core_snapshot'])!=plan[phase_id]:
                raise ValueError('Fixed auxiliary IO/training/summary count matrix')
        if kind=='full':
            if split_role=='generation_only':
                if (expected_named!=1028 or roles['core_snapshot']!=158
                    or sum(e['label']=='mm4.stage_a.complete_generation_return' for e in entries)!=1):
                    raise ValueError('Generation-only1028/158 exact split matrix')
            elif split_role=='score_saved':
                if expected_named!=463 or roles['core_snapshot']!=9 or saved_generation is None:
                    raise ValueError('Admitted saved-generation score463/9 matrix')
            elif (split_role is not None or expected_named!=1491 or roles['core_snapshot']!=164
                  or sum(e['label']=='mm4.wrapper.compact_'+phase_id for e in entries)!=1):
                raise ValueError('Frozen full endpoint1491 calls+163 core+1 wrapper snapshots')
        elif kind=='direct':
            if (expected_named!=749 or roles['core_snapshot']!=97
                or sum(e['label']=='mm4.wrapper.compact_direct' for e in entries)!=1):
                raise ValueError('Frozen Direct749 calls+96 core+1 wrapper snapshots')
        if kind in ('full','direct'):
            b,p=(48,192) if kind=='full' else (32,128)
            if (payload_seal is None or payload_seal['verified'] is not True
                or payload_seal['bundles']!=b or payload_seal['payloads']!=p
                or complete_comparison is None or complete_comparison['comparison']['passed'] is not True):
                raise ValueError('Actual payload and full returned-graph readback before success')
            target_labels=('modal.target_release:request','mm4.direct.target_cache_release:request')
            target_rows=[x for x in entries if x['label'] in target_labels]
            if split_role=='generation_only':
                if target_rows:raise ValueError('No target callback in first public generation job')
            elif split_role=='score_saved':
                if (len(target_rows)!=1 or saved_generation['payload_readback']!=payload_seal
                    or saved_generation['passed'] is not True):
                    raise ValueError('One later target callback after independent prior-job admission')
                # Sequence numbers belong to different journals. Do not compare
                # the new request id with the old generation seal's sequence.
            elif len(target_rows)!=1 or target_rows[0]['sequence']<=payload_seal['seal_sequence']:
                raise ValueError('Exactly one target/cache callback after the full byte seal')
        commands=[v['command'] for v in native if v.get('operation')=='native_numeric' and v.get('phase')=='request']
        terminals=[v for v in native if v.get('operation')=='native_worker_terminal']
        if kind=='full' and split_role!='generation_only':
            if (len(native)!=39 or commands!=['HELLO']+['LINEARIZE']*8+['QUIT']
                or len(terminals)!=1 or terminals[0]['exit_code']!=0 or terminals[0]['failed']):
                raise ValueError('Fresh native original39 callbacks/8 LINEARIZE/zeroVJP')
        elif native:raise ValueError('No native calls in Direct/training phases')
        return {'schema':'ndu.modal4.complete-typed-readback.v1','passed':True,'phase_id':phase_id,'kind':kind,
            'split_role':split_role,'saved_generation':saved_generation,
            'logical_returns':len(entries),'physical_captures':len(used),'frames':session.index['frame_count'],
            'logical_roles':dict(roles),'named_calls':expected_named,'work':expected_work,
            'all_complete_typed_originals':rows,'native_callbacks':len(native),'native_commands':commands,
            'native_terminal':terminals,'payload_seal':payload_seal,'complete_original_comparison':complete_comparison,
            'journal':{'bytes':session.index['bytes'],'sha256':session.index['sha256']},
            'immutable_cache':{'part_loads':session.loads,'appearances':session.cache_appearances,
                'hits':session.cache_hits,'max_scoped_bytes':session.max_cache_bytes,
                'cache_closed_per_part':True,'large_graph_reconstructed':False},
            'all_actual_process_source_and_archive_gates_still_required':True,'new_scientific_replay_calls':0}
    finally:session.close()
