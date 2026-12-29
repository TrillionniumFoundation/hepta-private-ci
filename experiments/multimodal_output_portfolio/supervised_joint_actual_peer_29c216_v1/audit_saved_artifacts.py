"""Read-only audit of immutable saved evidence, not a candidate evaluation.

Standard library only. Never imports a scientific module or calls a codec,
model, native process, finite difference, target source, network or Git.
Output is create-only; a failed audit retains its completed checks and error.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import ast
import hashlib
import json
import math
import os
import struct
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / 'hepta-private-ci/experiments/multimodal_output_portfolio'
ACTUAL = BASE / 'supervised_joint_once_20261227_9325'
SSE = BASE / 'supervised_sse_terminal_20261227_9325'
OLD = BASE / 'four_modal_training_20261227/recovery_source_v2r2/source'
BLOCKS = ('T_weight','T_bias','I_weight','I_bias','A_weight','A_bias',
          'V_weight','V_bias','modal_drive','critic_weight','critic_bias')
checks = []
pins = {}
report = {'schema':'ndu.supervised-joint-saved-artifact-audit.v1',
          'new_scientific_calls':0,'new_target_source_reads':0,
          'candidate_imports':0,'codec_replays':0,'Git_or_remote_actions':0,
          'checks_are_saved_evidence_assertions_not_experiments':True}

def require(label, condition):
    checks.append({'label':label,'passed':bool(condition)})
    if not condition:
        raise ValueError(label)

def read(path):
    path = Path(path)
    value = path.read_bytes()
    pins[str(path)] = {'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}
    return value

def obj(path):
    return json.loads(read(path))

def pin_equal(raw, expected):
    return len(raw)==expected['bytes'] and hashlib.sha256(raw).hexdigest()==expected['sha256']

def npy(raw):
    require('NPY magic', raw[:6]==b'\x93NUMPY')
    major,minor=raw[6:8]
    require('bounded NPY version', (major,minor) in ((1,0),(2,0),(3,0)))
    width=2 if major==1 else 4
    hlen=int.from_bytes(raw[8:8+width],'little')
    header=ast.literal_eval(raw[8+width:8+width+hlen].decode('latin1'))
    require('exact float64 C-layout header', set(header)=={'descr','fortran_order','shape'}
            and header['descr']=='<f8' and header['fortran_order'] is False
            and type(header['shape']) is tuple and all(type(n) is int and n>0 for n in header['shape']))
    body=raw[8+width+hlen:]
    n=math.prod(header['shape'])
    require('complete NPY words', len(body)==8*n)
    values=struct.unpack('<'+'d'*n,body)
    require('finite saved words', all(math.isfinite(v) for v in values))
    return {'shape':header['shape'],'body':body,'values':values}

def npz(path):
    raw=read(path)
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require('NPZ exact eleven blocks', set(z.namelist())=={n+'.npy' for n in BLOCKS}
                and len(z.infolist())==11)
        return {n:npy(z.read(n+'.npy')) for n in BLOCKS}

def sf(v):
    return {'numerator':str(v.numerator),'denominator':str(v.denominator),
            'approximation':float(v)}

def verify():
    manifest=obj(ACTUAL/'PUBLICATION_MANIFEST.json')
    archive_raw=read(ACTUAL/'review_originals_v1.zip')
    require('review ZIP complete SHA',pin_equal(archive_raw,manifest['review_bundle']))
    with zipfile.ZipFile(ACTUAL/'review_originals_v1.zip') as z:
        expected={m['name']:m for m in manifest['members']}
        require('review ZIP exact member set',len(expected)==38==len(z.infolist())
                and set(z.namelist())==set(expected))
        for name,pin in expected.items():
            raw=z.read(name)  # complete decompression/EOF/CRC, no candidate code
            require('review ZIP member '+name,pin_equal(raw,pin)
                    and read(ACTUAL/name)==raw)
    source=obj(ACTUAL/'frozen_source/SOURCE_MANIFEST.json')
    require('actual source manifest original SHA',pins[str(ACTUAL/'frozen_source/SOURCE_MANIFEST.json')]['sha256']
            =='307410482f8a8c8e68383bef110cfd0fd4884e57f74b0d8a898afb0665180a7a')
    require('fourteen immutable source entries',len(source['files'])==14)
    for name,pin in source['files'].items():
        require('frozen source '+name,pin_equal(read(ACTUAL/'frozen_source'/name),pin))
    require('qualified SSE terminal unchanged',
            hashlib.sha256(read(ACTUAL/'frozen_source/supervised_terminal.py')).hexdigest()
            =='bebda1936a1dca786368a60c256cc8d72ca3a205d96d22edee346e169634c8ff')
    protocol=obj(ACTUAL/'original/PROTOCOL.json')
    require('protocol original and frozen equal',read(ACTUAL/'original/PROTOCOL.json')
            ==read(ACTUAL/'frozen_source/PROTOCOL.json'))
    result=obj(ACTUAL/'original/RESULT.json')
    status=obj(ACTUAL/'original/STATUS.json')
    reader=obj(ACTUAL/'independent_readback/RESULT.json')
    require('reported actual/independent success',result['passed'] is True and status['passed'] is True
            and status['error'] is None and reader['passed'] is True)
    require('original archive distinct from review ZIP',manifest['full_original_archive']['included_in_review_bundle'] is False
            and reader['archive']=={k:manifest['full_original_archive'][k] for k in ('bytes','sha256')})
    exported=obj(ACTUAL/'independent_readback/EXPORT_MANIFEST.json')
    for name,pin in exported['files'].items():
        require('export exact '+name,pin_equal(read(ACTUAL/'independent_readback'/name),pin))

    before=npz(ACTUAL/'original/NEW11_BEFORE.npz')
    after=npz(ACTUAL/'original/NEW11_AFTER.npz')
    grads=npz(ACTUAL/'independent_readback/GRADIENTS_NEW11.npz')
    dirs=npz(ACTUAL/'independent_readback/DIRECTIONS_NEW11.npz')
    cp=obj(ACTUAL/'original/CHECKPOINTS.json')
    changes={c['name']:c for c in result['proposal_changes']}
    block_reports={}
    for name in BLOCKS:
        a,b,g,d=(v[name] for v in (before,after,grads,dirs))
        require('shared block shapes '+name,a['shape']==b['shape']==g['shape']==d['shape'])
        maximum=max(map(abs,g['values']))
        direction=tuple(x/maximum if maximum else 0. for x in g['values'])
        require('saved direction all original words '+name,
                struct.pack('<'+'d'*len(direction),*direction)==d['body'])
        bound=16. if name=='modal_drive' else 4.
        raw=tuple(x+(1./16.)*y for x,y in zip(a['values'],d['values'],strict=True))
        proposed=tuple(min(bound,max(-bound,x)) for x in raw)
        require('one-step projection all words '+name,
                struct.pack('<'+'d'*len(proposed),*proposed)==b['body'])
        changed=sum(a['body'][j:j+8]!=b['body'][j:j+8] for j in range(0,len(a['body']),8))
        clipped=sum(struct.pack('<d',x)!=struct.pack('<d',y) for x,y in zip(raw,proposed,strict=True))
        require('saved change count '+name,changed==changes[name]['changed_words']==reader['changed_words'][name]
                and clipped==changes[name]['clipped_words']==reader['clipped_words'][name])
        for phase,array in (('before',a),('after',b)):
            pin=cp[phase]['blocks'][name]
            require('checkpoint raw block '+phase+'/'+name,pin_equal(array['body'],pin)
                    and list(array['shape'])==pin['shape'] and pin['dtype']=='<f8')
        dot=sum((F.from_float(x)*F.from_float(y) for x,y in zip(g['values'],d['values'],strict=True)),F(0))
        require('nonnegative gradient-direction products '+name,dot>=0)
        block_reports[name]={'words':len(direction),'changed_words':changed,'clipped_words':clipped,
                             'maximum_absolute_gradient':maximum,'exact_saved_word_dot':sf(dot)}
    require('16255 changed words no clip',sum(r['words'] for r in block_reports.values())==16255
            and sum(r['changed_words'] for r in block_reports.values())==16255
            and sum(r['clipped_words'] for r in block_reports.values())==0)
    report['saved_update_chain']=block_reports

    hard=[obj(ACTUAL/('original/HARD_'+s+'.json')) for s in ('BEFORE','AFTER')]
    payload=obj(ACTUAL/'original/ALL_HARD_PAYLOAD_COMPARISONS.json')
    mode_count=Counter(); quality_count=Counter(); joint_count=Counter(); rows=[]
    pairs={}
    for p in payload['pairs']:
        key=(p['row'],tuple(p['key']),p['mode'])
        require('payload pair unique '+repr(key),key not in pairs)
        pairs[key]=p
        changed=(p['before_bytes'],p['before_sha256'])!=(p['after_bytes'],p['after_sha256'])
        require('payload pair identity '+repr(key),changed is p['changed'])
        mode_count[p['mode']]+=int(changed)
    require('192 complete pairs and 96 changes',len(pairs)==192 and sum(mode_count.values())==96)
    for i,(hb,ha) in enumerate(zip(hard[0]['rows'],hard[1]['rows'],strict=True)):
        require('same input packet row '+str(i),hb['packet_identity']==ha['packet_identity'])
        bmap={tuple(b['key']):b for b in hb['hard_bundles']}
        amap={tuple(b['key']):b for b in ha['hard_bundles']}
        require('24 static/paid bundles row '+str(i),set(bmap)==set(amap) and len(bmap)==24)
        deltas=[]
        for key in bmap:
            b,a=bmap[key],amap[key]
            qs=[]
            for phase,v in (('before',b),('after',a)):
                q=tuple(F(x) for x in v['per_modality_exact']);qs.append(q)
                require('exact joint from saved qualities '+repr((i,key,phase)),
                        sum(q,F(0))/8+min(q)/2==F(v['joint_exact'])
                        and all(float(x)==y for x,y in zip(q,v['per_modality'],strict=True)))
            dq=tuple(x-y for x,y in zip(qs[1],qs[0],strict=True))
            dj=F(a['joint_exact'])-F(b['joint_exact'])
            for m,v in enumerate(dq):
                label='increase' if v>0 else 'decrease' if v<0 else 'equal'
                quality_count[(m,label)]+=1
                if not pairs[i,key,m]['changed']:
                    require('unchanged payload unchanged quality '+repr((i,key,m)),v==0)
            joint_count['increase' if dj>0 else 'decrease' if dj<0 else 'equal']+=1
            deltas.append({'key':list(key),'joint_delta':sf(dj),
                           'modal_deltas':[sf(v) for v in dq]})
        rows.append({'row':i,'packet_identity':hb['packet_identity'],'bundle_deltas':deltas,
                     'root_policy_before':hb['routing_policy'],'root_policy_after':ha['routing_policy'],
                     'action_values_before':hb['action_values'],'action_values_after':ha['action_values']})
    require('all 48 hard text values unchanged',quality_count[0,'equal']==48 and mode_count[0]==0)
    report['hard_quality_saved_value_comparison']={'changed_payloads_by_mode':dict(mode_count),
        'modal_quality_directions':{str(m):{label:quality_count[m,label] for label in ('increase','decrease','equal')} for m in range(4)},
        'joint_quality_directions':dict(joint_count),'rows':rows,
        'original_codec_or_target_quality_function_replayed':False}
    for label in ('recursive_NDU','external_CE'):
        key='hard_'+label
        require('actual reported gain '+label,
                hard[1][label]-hard[0][label]==result[key+'_gain'])
    metrics=[]
    for index,value in enumerate(hard):
        top=max(range(16),key=lambda k:(value['constant_static_values'][k],-k))
        require('same-owner diagnostic maximum '+str(index),top==value['best_static_development_diagnostic'])
        best=value['constant_static_values'][top]
        require('distinct objective gaps '+str(index),value['external_CE']-best==value['CE_minus_best_static']
                and value['recursive_NDU']-best==value['NDU_minus_best_static'])
        metrics.append({'phase':('before','after')[index],'hard_recursive_NDU':value['recursive_NDU'],
                        'hard_external_CE':value['external_CE'],'best_static_CE':best,'best_static_mask':top,
                        'same_CE_gap':value['CE_minus_best_static'],'NDU_minus_static_CE':value['NDU_minus_best_static']})
    report['metrics']=metrics

    b2=obj(ROOT/'B2_PUBLIC_REFERENCE_PROJECTION.json')
    # Public F64 projections, not original typed coefficient words.
    report['B2_prior_reference']=b2['source_result']
    report['prior_shared_phase_keys']=list(b2['phases']['shared'])

    wire=obj(ACTUAL/'independent_readback/NATIVE_WIRE_RECORDS.json')
    requests={v['sequence']:v for v in wire['requests']}
    returns={v['sequence']:v for v in wire['returns']}
    require('42 complete native pairs',set(requests)==set(returns)==set(range(1,43)))
    commands=Counter();lin=[]
    for seq,req in requests.items():
        raw=bytes.fromhex(req['raw_hex']);ret=returns[seq];out=bytes.fromhex(ret['raw_hex'])
        row=raw[:-1].decode('ascii').split('\t');rr=out[:-1].decode('ascii').split('\t')
        require('native request/return SHA and exact framing '+str(seq),raw.endswith(b'\n') and out.endswith(b'\n')
                and hashlib.sha256(raw[:-1]).hexdigest()==req['request_sha256']
                and hashlib.sha256(out).hexdigest()==ret['return_sha256']
                and row[:2]==[req['command'],str(seq)]
                and rr[:4]==['OK',str(seq),req['command'],req['request_sha256']]
                and rr[-1]=='DENY_ALL')
        commands[req['command']]+=1
        if req['command']=='LINEARIZE':
            require('six actual LINEARIZE words '+str(seq),len(row)==9)
            lin.append({'sequence':seq,'conditioning_digest':row[2],'words':row[3:]})
    require('native command matrix',commands=={'HELLO':1,'LINEARIZE':32,'VJP':8,'QUIT':1})
    for i in range(8):
        require('fixed actual event-law/increment words '+str(i),
                all(lin[i]['words'][:4]==lin[i+8*j]['words'][:4] for j in (1,2,3)))
    report['native_wire_audit']={'commands':dict(commands),'fixed_law_matches':8,
        'groups':['hard_before','smooth_before','hard_after','smooth_after'],
        'LINEARIZE_requests':lin,'coefficients_not_present_in_wire_export':True,
        'original_full_archive_not_reopened_here':True}
    require('terminal wire success',wire['terminal']['exit_code']==0 and wire['terminal']['failed'] is False
            and wire['terminal']['commands']==42 and wire['terminal']['contexts']==32)
    report['actual_recorded_work']=result['work']
    report['actual_source_guard_vs_independent_scope']={
        'old23_and_kernel_freeze_source_enforced':True,
        'all_post_old23_arrays_independently_exported':False,
        'same_input_root_dependency_proof_required_for_preferences':True,
        'post_preference_coefficients_not_exported_in_review_subset':True,
        'independent_Direct_optimizer_in_this_actual_run':False,
        'best_static_reuses_shared_updated_generator':True}
    report['full_archive_readback_is_an_existing_independent_receipt']=reader
    report['review_archive_fully_verified_here']={k:manifest['review_bundle'][k] for k in ('bytes','sha256')}
    report['original_full_archive_pin']=manifest['full_original_archive']

if __name__=='__main__':
    try:
        verify();report['passed']=True
    except BaseException as exc:
        report['passed']=False;report['error']={'type':type(exc).__name__,'message':str(exc),
                                             'traceback':traceback.format_exc()}
    report['checks']=checks
    report['input_pins']=pins
    path=ROOT/'SAVED_EVIDENCE_READBACK.json'
    raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if path.read_bytes()!=raw:raise IOError('audit readback differs')
    print(json.dumps({'passed':report['passed'],'assertions':len(checks),'bytes':len(raw),
                      'sha256':hashlib.sha256(raw).hexdigest(),'path':str(path)}))
    raise SystemExit(0 if report['passed'] else 1)
