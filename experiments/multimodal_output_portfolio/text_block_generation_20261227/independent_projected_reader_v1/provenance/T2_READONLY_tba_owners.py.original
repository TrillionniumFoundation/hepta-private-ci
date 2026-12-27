"""Original words and exact returned LP margins; no solver or model invocation."""
import ast,hashlib,io,zipfile
from fractions import Fraction as F
import numpy as np
from actor72_io import read,save,identity
from actor72_support import digest
from tba_contract import *
from tba_words import arrays,owner_identity,seal,same,human

def profiles():
    answer={}
    for name in ('initial_walsh_field.py','learned_mass_readout.py'):
        for n in ast.parse(read(OUTPUT/'source/vendor'/name,1<<20)).body:
            if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PROFILE' for t in n.targets):answer[name]=ast.literal_eval(n.value)
    return answer

def audit(frames,admitted,out,check,gate):
    sel=frames['selected'];final=frames['final'];owner=sel['original_owner_restore'][0]['value']
    a=owner_identity(owner,profiles(),check,'original restored owner')
    check('original complete owner identity',owner['identity']==BASE==final['base_owner_identity'] and final['original_parameter_words']==829287 and final['new_parameter_words_per_T']==6392 and set(frames['owners'])=={BASE} and len(frames['owners'][BASE])==1)
    raw=sel['original_owner_file'][0]['value'];check('original owner NPZ preserved bytes',identity(raw)==OWNER_NPZ);desc={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check('original NPZ23 members',set(z.namelist())=={n+'.npy' for n in NAMES} and len(z.infolist())==23)
        for name,original_return in zip(NAMES,sel['original_owner_array']):
            v=np.load(io.BytesIO(z.read(name+'.npy')),allow_pickle=False,max_header_size=65536)
            check('original words unchanged '+name,same(v,a[name]) and same(original_return['value'],v))
            desc[name]={'shape':list(v.shape),'dtype':v.dtype.str,'words':v.size,'bytes':v.nbytes,'sha256':hashlib.sha256(v.tobytes()).hexdigest()}
    check('all graph original owners unchanged',list(frames['owners'][BASE].values())[0]=={n:{k:desc[n][k] for k in ('dtype','shape','bytes','sha256')} for n in NAMES})
    owners={'zero':final['zero_T_owner'],**{k:p['owner'] for k,p in final['new_T_proposals'].items()}}
    checkpoints=admitted['rows']['T_OWNER_IDENTITIES.json'];owner_rows={}
    for kind,o in owners.items():
        gate();w=o['weight'];b=o['bias'];domain=':'.join(('natural400.actual-state.shared-text-block.v1','owner',BASE,SOURCE_SHA,'first_min4_original_missing_byte_offsets',o['beta'].hex()))
        check('bounded exact T owner '+kind,o['base_owner_identity']==BASE and o['source_manifest_sha256']==SOURCE_SHA and type(o['beta']) is float and o['beta']==1.0 and w.dtype.str==b.dtype.str=='<f8' and w.shape==(4,94,16) and b.shape==(4,94) and np.isfinite(w).all() and np.isfinite(b).all() and np.abs(w).max()<=4 and np.abs(b).max()<=4 and w.size+b.size==6392 and seal(domain,(('weight',w),('bias',b)))==o['identity'])
        pin=checkpoints[kind];raw=read(SCIENCE/pin['file'],1<<20,{k:pin[k] for k in ('bytes','sha256')})
        with np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=65536) as z:check('all T checkpoint words '+kind,set(z.files)=={'weight','bias'} and same(z['weight'],w) and same(z['bias'],b))
        check('T checkpoint metadata '+kind,pin['identity']==o['identity'] and pin['base_owner_identity']==BASE and pin['source_manifest']==SOURCE_SHA and pin['parameter_words']==6392 and pin['all_words_read_back'] is True and pin['automatic_adoption'] is False)
        owner_rows[kind]={'identity':o['identity'],'words':6392,'weight_sha256':hashlib.sha256(w.tobytes()).hexdigest(),'bias_sha256':hashlib.sha256(b.tobytes()).hexdigest(),'checkpoint':pin}
    check('actual zero T words',not np.any(owners['zero']['weight']) and not np.any(owners['zero']['bias']))
    reports=proposals(frames,owners,check,gate)
    save(out/'ORIGINAL_AND_T_OWNER_WORD_IDENTITIES.json',{'original_owner':BASE,'original_words':829287,'all_original_blocks':desc,'new_T_owners':owner_rows,'original_words_unchanged':True})
    save(out/'EXACT_LP_MARGIN_AND_REALIZATION.json',human(reports))
    return {'base':owner,'arrays':a,'T':owners,'proposals':reports}

def proposals(frames,owners,check,gate):
    final=frames['final'];sel=frames['selected'];csr=[v for n,v in frames['snapshots'].items() if n.endswith('_actual_solver_CSR')];reports={}
    for rank,kind in enumerate(('shared_T','strong_direct_T')):
        gate();p=final['new_T_proposals'][kind];samples=p['samples'];m=p['matrix'];raw=p['complete_solver_return'];audit=p['proposal_check'];returned=sel['bounded_T_LP'][rank]
        check('LP raw and checked return '+kind,same(raw,returned['value']) and same(sel['bounded_T_LP_matrix'][rank]['value'],m) and same(sel['exact_T_margin_check'][rank]['value'],audit) and same(returned['request']['value']['args'][0],m))
        points=POINTS if kind=='shared_T' else ((),)
        check('same capacity fixed sample menu '+kind,tuple((s['ordinal'],s['path']) for s in samples)==tuple((i,path) for i in (0,1) for path in points) and len(samples)==(10 if rank==0 else 2) and p['same_capacity_and_limits_as_other_proposal'] is True and m['samples_identity']==digest(samples) and m['shape'][1]==6393 and 0<m['shape'][0]<=3720 and len(m['data'])<=130200)
        labels=[]
        for sid,s in enumerate(samples):
            origin=final['initial_generation']['rows'][s['ordinal']][s['path']];t=origin['terminal_composed'];al=s['alignment'];positions=origin['packet']['memories'][0]['missing'][:4]
            check('actual sample feature and head '+kind+str(sid),s['packet_identity']==origin['packet']['identity'] and s['composed_identity']==t['identity'] and s['source_generation_capture']==origin['tb2_complete_capture'] and same(s['feature_words'],t['head_tape']['features'][0]) and same(s['original_text'],t['head_tape']['outputs'][0][0]) and al['selected_positions']==positions and al['incumbent']==origin['emitted']['payloads'][0])
            check('input-only legal text edit '+kind+str(sid),tuple(sorted(set(positions)))==positions and len(positions)<=4 and len(al['proposed_bytes'])==len(al['incumbent']) and all(al['proposed_bytes'][j]==al['incumbent'][j] for j in range(len(al['incumbent'])) if j not in positions) and all(33<=c<=126 for c in al['labels']) and tuple(al['proposed_bytes'][j] for j in positions)==al['labels'])
            for slot,(off,c) in enumerate(zip(positions,al['labels'])):labels.extend((sid,slot,off,c-33,other) for other in range(94) if other!=c-33)
        check('complete94 class constraints '+kind,m['constraint_labels']==tuple(labels) and m['shape'][0]==len(labels) and m['bounds']==((-4.,4.),)*6392+((0.,4.),) and m['beta']==1.0 and m['method']=='highs-ds' and np.count_nonzero(m['objective'])==1 and m['objective'][-1]==-1)
        c=csr[rank];check('complete actual CSR controls '+kind,c['shape']==m['shape'] and same(c['rhs'],m['rhs']) and same(c['objective'],m['objective']) and c['bounds']==m['bounds'] and c['method']==m['method'] and c['options']==m['options'])
        check('canonical CSR total '+kind,len(c['data'])==len(m['data'])==35*len(labels) and c['indptr'].shape==(len(labels)+1,) and int(c['indptr'][-1])==len(c['data']))
        ok=True
        for ri,(sid,slot,off,t,other) in enumerate(labels):
            f=tuple(float(v) for v in samples[sid]['feature_words'])+(1.,);cols=[];values=[]
            for j,v in enumerate(f):cols.extend(((slot*94+t)*17+j,(slot*94+other)*17+j));values.extend((-v,v))
            cols.append(6392);values.append(1.);at=35*ri
            ok=ok and np.array_equal(m['row'][at:at+35],np.full(35,ri,dtype='<i4')) and np.array_equal(m['col'][at:at+35],np.array(cols,dtype='<i4')) and same(m['data'][at:at+35],np.array(values,dtype='<f8'))
            lo,hi=map(int,c['indptr'][ri:ri+2]);order=sorted(range(35),key=lambda j:cols[j]);ok=ok and hi-lo==35 and np.array_equal(c['indices'][lo:hi],np.array([cols[j] for j in order],dtype='<i4')) and same(c['data'][lo:hi],np.array([values[j] for j in order],dtype='<f8'))
        check('every original sparse operand '+kind,bool(ok))
        x=raw.get('x');eligible=(raw.get('status')==0 and raw.get('success') is True and type(x) is np.ndarray and x.dtype.str=='<f8' and x.shape==(6393,) and np.isfinite(x).all() and np.max(np.abs(x[:6392]))<=4 and 0<float(x[-1])<=4);margins=[]
        if eligible:
            v=x[:6392].reshape(4,94,17)
            for sid,slot,off,t,other in labels:
                s=samples[sid];f=tuple(F.from_float(float(z)) for z in s['feature_words'])+(F(1),)
                gap=F.from_float(float(s['original_text'][off,33+t]))-F.from_float(float(s['original_text'][off,33+other]))
                margins.append(gap+sum(((F.from_float(float(v[slot,t,j]))-F.from_float(float(v[slot,other,j])))*f[j] for j in range(17)),F()))
            check('all exact returned-word margins '+kind,tuple(margins)==audit['exact_margin_values'] and min(margins)==audit['minimum_exact_margin'])
        else:check('ineligible LP empty margin vector '+kind,audit['exact_margin_values']==())
        supported=bool(eligible and min(margins)>0);check('ordinary failure fallback '+kind,audit['supported']==supported and p['fallback_to_zero']==(not supported))
        w=x[:6392].reshape(4,94,17)[:,:,:16] if supported else owners['zero']['weight'];b=x[:6392].reshape(4,94,17)[:,:,16] if supported else owners['zero']['bias']
        check('owner exactly solver or zero '+kind,same(p['owner']['weight'],w) and same(p['owner']['bias'],b))
        realization=final['candidate_generation']['realization'][kind];equal=[]
        for s,r in zip(samples,realization['rows']):
            actual=(final['candidate_generation']['shared'][s['ordinal']][s['path']] if kind=='shared_T' else final['candidate_generation']['strong'][s['ordinal']])['emitted']['payloads'][0];eq=actual==s['alignment']['proposed_bytes'];equal.append(eq)
            check('full reachable realization '+kind+str(len(equal)),r=={'row':s['ordinal'],'path':s['path'],'proposed':s['alignment']['proposed_bytes'],'actual':actual,'equal':eq})
        check('construction separate from objective '+kind,realization['every_reachable_output_realized']==all(equal) and realization['construction_usable']==(supported and all(equal)))
        reports[kind]={'solver_status':raw.get('status'),'solver_success':raw.get('success'),'supported':supported,'fallback_to_zero':p['fallback_to_zero'],'samples':len(samples),'constraints':len(labels),'exact_margin_values':margins,'minimum_exact_margin':min(margins) if margins else None,'actual_realization':realization,'parameter_words':6392,'not_global_quality_or_optimality':True}
    return reports
