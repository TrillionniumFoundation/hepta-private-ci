"""Bounded inert reader for the pinned portable original-return stream.

No original candidate module is imported. Selection uses fixed identities and
receipt links, including the actual initial-owner receipt (not phase alone).
"""
import base64
import hashlib
import json
import struct
from pathlib import Path
import profile as P
from words import Word, Vector, Ratio, Ref, binary64, rational, canonical_json

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def unique(pairs):
    out={}
    for k,v in pairs:
        need(type(k) is str and k not in out,'Unique JSON string keys required')
        out[k]=v
    return out

def loads(data):
    return json.loads(data,object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def verify_file(path, pin):
    path=Path(path)
    need(path.is_file() and path.stat().st_size==pin['bytes'],'Saved input size/type mismatch')
    h=hashlib.sha256()
    with path.open('rb') as f:
        while True:
            block=f.read(1024**2)
            if not block:
                break
            h.update(block)
    need(h.hexdigest()==pin['sha256'],'Saved input full SHA mismatch')
    return path

def decode(encoded,raw,prior):
    ranges=[]
    nodes=0
    def rec(v,depth=0):
        nonlocal nodes
        nodes+=1
        need(nodes<=100000 and depth<=64,'Original frame typed graph cap')
        if type(v) is list:
            return [rec(x,depth+1) for x in v]
        if type(v) is dict:
            need(len(v)==1,'Exactly one original typed tag required')
            key=next(iter(v))
            val=v[key]
            if key=='$f64':
                need(type(val) is int and val>=0,'Original scalar offset')
                ranges.append((val,val+8))
                return Word(raw[val:val+8].hex())
            if key=='$vector_f64':
                need(type(val) is list and len(val)==2,'Original vector descriptor')
                off,n=val
                need(type(off) is int and type(n) is int and off>=0 and 0<=n<=100000,'Original vector range')
                ranges.append((off,off+8*n))
                return Vector(tuple(Word(raw[j:j+8].hex()) for j in range(off,off+8*n,8)))
            if key=='$fraction':
                n,d=val
                need(type(n) is str and type(d) is str and len(n)<=1300 and len(d)<=1300,
                     'Original fraction text cap')
                need(str(int(n))==n and str(int(d))==d,'Canonical fraction integers')
                return Ratio(int(n),int(d))
            if key=='$receipt':
                need(type(val) is int and 0<=val<prior,'Original receipt must point backward')
                return Ref(val)
            if key=='$bytes':
                return base64.b64decode(val,validate=True)
            if key=='$tuple':
                need(type(val) is list,'Original tuple tag')
                return tuple(rec(x,depth+1) for x in val)
            if key=='$dict':
                need(type(val) is list,'Original dictionary tag')
                return unique((k,rec(x,depth+1)) for k,x in val)
            raise ValueError('Unknown original typed tag')
        need(v is None or type(v) in (str,int,bool),'No untyped float in original frame')
        return v
    out=rec(encoded)
    cursor=0
    for lo,hi in sorted(ranges):
        need(lo==cursor and lo<=hi<=len(raw),'Raw words must exactly partition the original payload')
        cursor=hi
    need(cursor==len(raw),'Unreferenced original raw bytes')
    return out

def equal_fraction(w,n,d=1):
    wn,wd=w.ratio()
    return wn*d==n*wd

def coefficient_data(declaration):
    names={'eta':'eta','rho':'rho','kappa':'kappa','price':'price',
           'low':'head_low','span':'head_span'}
    out={k:declaration[v] for k,v in names.items()}
    need(all(isinstance(x,Word) for x in out.values()),'Typed coefficient words required')
    rn,rd=out['rho'].ratio()
    out['a']=binary64(rn+rd,rd)
    an,ad=out['a'].ratio()
    kn,kd=out['kappa'].ratio()
    pn,pd=out['price'].ratio()
    need(equal_fraction(out['eta'],4),'Fixed eta word')
    need(an*200>=209*ad and 0<=kn*32<=kd and (an*kd+kn*ad)*10<=11*ad*kd,
         'Smooth-reference monotone cubic coefficient domain')
    need(0<=pn*1000<=pd,'Fixed fee word domain')
    need(out['rho']==binary64(1,20) and out['kappa']==binary64(1,32)
         and out['price']==binary64(1,2000) and out['low']==binary64(-35,100)
         and out['span']==binary64(135,100),'Original constant-expression projections')
    diff_n,diff_d=rational(an*rd-(rd+rn)*ad,ad*rd)
    info={'coefficients':out,'a_source_expression':'model.F: (1.0 + P.RHO)',
          'a_semantics':'exact real value of RN-even-binary64(1 + rho_word)',
          'a_is_original_typed_capture':False,
          'unrounded_one_plus_rho':Ratio(*rational(rd+rn,rd)),
          'a_minus_unrounded':Ratio(diff_n,diff_d),
          'derivation':'integer ties-to-even from pinned original source expression and rho word'}
    return info

def graph_input(row,graph,metrics):
    """Validate saved layout and algebraic provenance; do not run a codec/model."""
    rid=row['row_id']
    need(row['split']=='train' and row['pattern'].bit_count()%2==0,'Fixed training parity')
    need(type(row['pattern']) is int and 0<=row['pattern']<16
         and type(row['prefix']) is int and 0<=row['prefix']<6
         and rid=='x%02d.p%d'%(row['pattern'],row['prefix']),'Original public identity format')
    need(graph['row_id']==metrics['row_id']==rid and graph['arm']==metrics['arm']==P.ARM,'Cross-record row/arm join')
    need(row['warmup_n']==graph['warmup_n'] and 0<=row['warmup_n']<=12,'Original warmup count')
    words=graph['words'].words
    meta=graph['nodes']
    need(len(words)==576 and len(meta)==21,'Original complete graph layout')
    x=row['input'].words
    need(len(x)==4 and all(equal_fraction(w,1) or equal_fraction(w,-1) for w in x),'Four fixed input signs')
    need(all(equal_fraction(w,1 if row['pattern']&(1<<j) else -1) for j,w in enumerate(x)),
         'Original pattern/sign identity')
    need(row['target']==bytes(255 if w.ratio()[0]>0 else 0 for w in x),
         'Original public identity-task target bytes')
    nodes={}
    cursor=0
    expected_paths=['']+[str(m)+s for m in range(4) for s in ('','0','1','2','3')]
    need([m[0] for m in meta]==expected_paths,'Complete fixed preorder 21-state graph')
    for path,remaining,n,d,payload,off,length in meta:
        need(remaining==2-len(path) and off==cursor and length==(96 if remaining else 6),
             'Fixed remaining/offset/length layout')
        cursor+=length
        g=Ratio(n,d)
        need(49*d<=100*n<=100*d,'Reachable hard-quality domain')
        raw=words[off:off+4]
        for rw,xw in zip(raw,x):
            rn,rd=rw.ratio(); xn,xd=xw.ratio()
            need(-rd<=rn<=rd and rn*xn>=0,'Signed reachable raw-state condition')
        gross_word=words[off+5]
        need(gross_word==binary64(n,d),'Saved gross word equals RN of original exact quality')
        gn,gd=gross_word.ratio()
        need(49*gd<=100*gn<=100*gd,'Word-real gross values in the proved common domain')
        bytes_value=bytes.fromhex(payload)
        need(len(bytes_value)==4,'Saved endpoint bytes')
        target=row['target']
        error=sum(abs(a-b) for a,b in zip(bytes_value,target))
        need(n*1020==(1020-error)*d,'Saved byte/quality provenance equality')
        feature=words[off+6:off+28] if remaining else ()
        if remaining:
            expected=list(x)
            for xw,rw in zip(x,raw):
                xn,xd=xw.ratio(); rn,rd=rw.ratio()
                expected.append(binary64(xd*rd-xn*rn,2*xd*rd))
            expected.extend((binary64(remaining,2),binary64(row['warmup_n'],12)))
            expected.extend(binary64(0) for _ in range(12))
            need(tuple(expected)==feature,'Original feature words and fixed visible-state formula')
        nodes[path]={'remaining':remaining,'raw':Vector(tuple(raw)),
                     'feature':Vector(tuple(feature)),'gross_word':gross_word,
                     'gross_fraction':g,'payload':bytes_value}
    need(cursor==576,'All original forward words covered')
    paths=metrics['paths']; pw=metrics['path_words'].words
    expected_tags=['S']+[str(m)+s for m in range(4) for s in ('S','0','1','2','3')]
    need(len(paths)==21 and len(pw)==84 and [x[0] for x in paths]==expected_tags,'Full fixed termination paths')
    terminal=[]
    for i,(tag,steps,critics,payload,g,fee,net) in enumerate(paths):
        path=tag[:-1] if tag.endswith('S') else tag
        node=nodes[path]
        need(steps==len(path) and critics==(len(path)+1 if tag.endswith('S') else 2),
             'Exact action/critic path-count provenance')
        need(g==node['gross_fraction'] and payload==node['payload'].hex(),'Path terminal/graph join')
        fn,fd=rational(row['warmup_n']+steps+critics,2000)
        nn,nd=rational(g.n*fd-fn*g.d,g.d*fd)
        need(fee==Ratio(fn,fd) and net==Ratio(nn,nd),'Exact Fraction fee and hard-net provenance')
        need(pw[4*i+2]==binary64(nn,nd) and pw[4*i+3]==binary64(g.n,g.d),
             'Separate saved F64 hard-net/gross projections')
        wn,wd=pw[4*i+2].ratio()
        terminal.append({'tag':tag,'path':path,'steps':steps,'critics':critics,
                         'hard_net_word':pw[4*i+2],'gross_fraction':g,
                         'fee_fraction':fee,'net_fraction':net,
                         'word_minus_fraction':Ratio(*rational(wn*nd-nn*wd,wd*nd)),
                         'saved_probability_word':pw[4*i],
                         'saved_log_probability_word':pw[4*i+1]})
    return {'row_id':rid,'warmup_n':row['warmup_n'],'nodes':nodes,'terminals':terminal}

def load_inputs(package,binding,store):
    pins=loads((Path(package)/'metadata/INPUT_PINS.json').read_bytes())
    mapping=binding['input_paths']
    need(set(mapping)==set(pins['files']),'Exact fixed input-name set')
    paths={k:verify_file(mapping[k],p) for k,p in pins['files'].items()}
    before=loads(paths['SOURCE_BEFORE.json'].read_bytes())
    after=loads(paths['SOURCE_AFTER.json'].read_bytes())
    need(before==after,'Original source-before/after equality')
    members={x['name']:x for x in before['members']}
    for name in ('model.py','protocol.py','records.py','experiment.py','action_portfolio_solver.py'):
        need(name in members and all(members[name][k]==pins['sources'][name][k] for k in ('bytes','sha256')),
             'Actual original source and pinned mathematical source identity')
    for name,path in paths.items():
        if name not in ('records/RETURNS.bin','records/INDEX.json'):
            store.file('original_small/'+name,path.read_bytes())
    index=loads(paths['records/INDEX.json'].read_bytes())
    need(index['calls']==5537 and index['bytes']==22294597 and len(index['entries'])==11084
         and not index['open_calls'] and not index['failures'],'Complete original fixed stream counts')
    old_readback=loads(paths['FULL_TYPED_READBACK.json'].read_bytes())
    need(old_readback.get('passed') is True and old_readback.get('eof') is True,'Original complete typed readback')
    selected={}; selected_bytes=0; scan_hash=hashlib.sha256(); raw_hash=hashlib.sha256()
    rows={}; row_ids={}; owners={}; graphs={}; metrics={}; contexts={}; declaration=None
    open_calls={}; seen_calls=set(); labels={}; raw_bytes=0; cursor=0
    chosen_requests={}
    def retain(record_id,frame):
        nonlocal selected_bytes
        if record_id in selected:
            return
        selected_bytes+=len(frame)
        need(selected_bytes<=P.SELECTED_CAP,'Selected original frame cap')
        name='original_frames/%05d.frame'%record_id
        pin=store.file(name,frame)
        selected[record_id]={'name':name,'bytes':len(frame),'sha256':sha(frame),
                             'original_index':index['entries'][record_id]}
    with paths['records/RETURNS.bin'].open('rb') as f:
        for rid,entry in enumerate(index['entries']):
            at,size,digest=entry
            need(type(size) is int and 16<=size<=256*1024 and at==cursor,'Original fixed frame bounds')
            frame=f.read(size)
            need(len(frame)==size and sha(frame)==digest,'Original full frame SHA')
            scan_hash.update(frame);cursor+=size
            hn,rn=struct.unpack('<QQ',frame[:16])
            need(16+hn+rn==size,'Original header/word size')
            header=loads(frame[16:16+hn]);raw=frame[16+hn:]
            need(type(header) is list and len(header)==5,'Original header shape')
            event,label,cid,refs,encoded=header
            need(all(type(i) is int and 0<=i<rid for i in refs),'Original backward references')
            value=decode(encoded,raw,rid)
            raw_hash.update(raw);raw_bytes+=len(raw)
            labels[event]=labels.get(event,0)+1
            if event=='request':
                need(type(cid) is int and cid not in seen_calls,'Unique original call ID')
                seen_calls.add(cid);open_calls[cid]=(label,rid,value,frame)
                continue
            if event=='snapshot':
                need(cid is None,'Snapshot has no call ID')
                if label=='frozen_protocol':
                    need(declaration is None,'Unique frozen protocol snapshot')
                    declaration=value;retain(rid,frame)
                elif label=='actor.initial_owner' and value.get('arm')==P.ARM:
                    need('initial' not in owners,'Unique actual initial owner')
                    owners['initial']={'record_id':rid,'words':value['initial']}
                    retain(rid,frame)
                continue
            need(event in ('return','failed') and cid in open_calls,'Original call closure')
            old_label,qid,request,qframe=open_calls.pop(cid)
            need(label==old_label and event=='return','Original successful return correspondence')
            keep=False
            if label=='public.make_reachable_row' and value['split']=='train':
                name=value['row_id'];need(name not in rows,'Unique training row')
                rows[name]=value;row_ids[qid]=name;row_ids[rid]=name;keep=True
            elif label=='actor.single_block_normalized_update' and request.get('arm')==P.ARM and request.get('step_index')==15:
                need('after_fixed_step_16' not in owners,'Unique fixed step-16 owner')
                owners['after_fixed_step_16']={'record_id':rid,'words':value['after']};keep=True
            elif label=='actor.row_forward' and request.get('arm')==P.ARM:
                phase=request.get('phase');name=request.get('row_id')
                if phase in P.PHASES and name in rows and phase in owners:
                    owner_ref=request.get('parameter_original')
                    if owner_ref==Ref(owners[phase]['record_id']):
                        need(request.get('parameter_field')==('initial' if phase=='initial' else 'after')
                             and row_ids.get(request['row_original'].record_id)==name,'Exact forward owner/row links')
                        key=(phase,name);need(key not in graphs,'Unique selected full forward')
                        graphs[key]={'record_id':rid,'value':value};chosen_requests[rid]=key;keep=True
            elif label=='actor.hard_path_metrics':
                ref=request.get('forward_original')
                if isinstance(ref,Ref) and ref.record_id in chosen_requests:
                    key=chosen_requests[ref.record_id]
                    need(key not in metrics and row_ids.get(request['row_original'].record_id)==key[1],
                         'Exact metric/forward/row links')
                    metrics[key]={'record_id':rid,'value':value};keep=True
            elif label=='actor.context' and request.get('arm')==P.ARM and request.get('phase') in P.PHASES:
                phase=request['phase'];keys=[chosen_requests.get(x.record_id) for x in request['row_forwards']]
                if len(keys)==48 and all(k is not None and k[0]==phase for k in keys):
                    need(tuple(k[1] for k in keys)==request['rows'],'Context exact row order')
                    need(('J',phase) not in contexts,'Unique selected J context')
                    contexts['J',phase]={'record_id':rid,'rows':request['rows'],'word':value['objective']};keep=True
            elif label=='actor.context_hard_metrics' and request.get('arm')==P.ARM and request.get('phase') in P.PHASES:
                phase=request['phase'];ids=tuple(x.record_id for x in request['row_metrics'])
                mapping_ids={v['record_id']:k for k,v in metrics.items()}
                keys=[mapping_ids.get(i) for i in ids]
                if len(keys)==48 and all(k is not None and k[0]==phase for k in keys):
                    need(('H',phase) not in contexts,'Unique selected H context')
                    contexts['H',phase]={'record_id':rid,'rows':tuple(k[1] for k in keys),
                                         'word':value['external_hard_net_CE']};keep=True
            if keep:
                retain(qid,qframe);retain(rid,frame)
        need(not f.read(1),'Exact original stream EOF')
    need(not open_calls and len(seen_calls)==5537 and cursor==index['bytes'],'Complete original stream closure')
    need(scan_hash.hexdigest()==pins['files']['records/RETURNS.bin']['sha256'],'Complete original stream SHA')
    need(raw_hash.hexdigest()==old_readback['concatenated_raw_sha256'] and raw_bytes==old_readback['raw_word_bytes'],
         'Original concatenated words identity')
    need(labels==old_readback['events'],'Original event counts')
    need(len(rows)==48 and len(owners)==2 and len(graphs)==len(metrics)==96 and len(contexts)==4,'Fixed selected matrix')
    need(set(rows)=={'x%02d.p%d'%(i,j) for i in range(16) if i.bit_count()%2==0 for j in range(6)},
         'Exactly the predeclared 48 public training identities')
    order=contexts['J','initial']['rows']
    need(set(order)==set(rows) and all(v['rows']==order for v in contexts.values()),'Common ordered 48-context law')
    common={}
    for name in order:
        first=graph_input(rows[name],graphs['initial',name]['value'],metrics['initial',name]['value'])
        second=graph_input(rows[name],graphs['after_fixed_step_16',name]['value'],metrics['after_fixed_step_16',name]['value'])
        # Original policy probabilities differ. State, terminal and fee inputs do not.
        for item in (first,second):
            for terminal in item['terminals']:
                terminal.pop('saved_probability_word');terminal.pop('saved_log_probability_word')
        need(first==second,'Policy-only fixed state/terminal/fee identity')
        common[name]=first
    for phase,owner in owners.items():
        need(isinstance(owner['words'],Vector) and len(owner['words'].words)==115,'Complete 115-word owner')
        for w in owner['words'].words:
            n,d=w.ratio();need(abs(n)<=4*d,'Original owner fixed box')
            if phase=='initial':
                need(n==0,'The fixed original zero initial owner')
    coeff=coefficient_data(declaration)
    source_proof={'source_pins':pins,'selected_originals':{str(k):v for k,v in selected.items()},'selected_bytes':selected_bytes,
                  'full_stream_frames':11084,'full_stream_calls':5537,
                  'full_stream_sha256':scan_hash.hexdigest(),'concatenated_raw_sha256':raw_hash.hexdigest(),
                  'unselected_ancestor_receipts_resolve_in_the_pinned_external_original_stream':True,
                  'selection_uses_only_fixed_arm_phase_train_identity_and_receipt_links':True}
    store.file('original_index/INDEX.original.json',paths['records/INDEX.json'].read_bytes())
    store.file('INPUT_SOURCE_PROOF.json',store.encode(source_proof))
    return {'coefficient_definition':coeff,'owners':owners,'row_order':order,'rows':common,
            'machine_context_words':{phase:{kind:contexts[kind,phase] for kind in ('J','H')} for phase in P.PHASES},
            'source_proof':source_proof}
