"""Read-only extraction. No archived Python module, runner, model or native binary is executed."""
from pathlib import Path
from hashlib import sha1,sha256
import sys,json
HEAD='f3fcce7363a40f408711cab88a21170b9c1a1712'
BASE='research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_conditional_selector_v1/'
SRC='actual/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/'
QUAL=SRC+'shared_capture_conditional_selector_qualification_v1/'
SEL=SRC+'shared_capture_conditional_selector_v1/'
OUT='actual/results/'
ROOT=Path(__file__).resolve().parent


def ensure(x,label):
    if not x:raise ValueError(label)


def identity(raw):return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())


class Reader:
    def __init__(self,location):
        self.where=Path(location)
        self.pins={}
        meta=self.where/'project-preview'/'main_delta_next.json'
        self.shards=meta.is_file()
        if self.shards:
            d=json.loads(meta.read_bytes())['ranges'][1]
            ensure(d['to']==HEAD,'wrong snapshot')
            self.files={k[len(BASE):]:oid for k,oid,*_ in d['changes'] if k.startswith(BASE)}
        else:
            freeze=json.loads((ROOT/'capture_facts.json').read_bytes())['sources']
            self.files={k:r['oid'] for k,r in freeze.items()}
            if (self.where/BASE).is_dir():self.where=self.where/BASE

    def raw(self,k):
        oid=self.files[k]
        if self.shards:
            parts=sorted((self.where/'verified-blobs').glob(oid+'.*'))
            raw=b''.join(f.read_bytes() for f in parts)
        else:raw=(self.where/k).read_bytes()
        ensure(sha1(b'blob %d\x00'%len(raw)+raw).hexdigest()==oid,k)
        self.pins[k]=dict(oid=oid,**identity(raw))
        return raw

    def __call__(self,k):return json.loads(self.raw(k))


def graph(raw,n):
    rows=raw.decode('ascii').splitlines()
    ensure(rows[0]=='HEPTA_STOCHASTIC_FINITE_NDU_V1','schema')
    ensure(rows[2].split()[1:]==
          ['3ff0000000000000','3f947ae147ae147b','3f747ae147ae147b','3fb999999999999a',
           '4010000000000000','3fa0000000000000'],'profile')
    ensure(list(map(int,rows[3].split()[1:]))==[9,36+5*n,40,35+5*n,0,10**10],'shape')
    actions={}
    atoms={}
    cursor=iter(rows[4:])
    for i in range(36+5*n):
        node,key,depth,m=next(cursor).split()
        layer=(i+4)//5 if i else 0
        ensure(node=='NODE' and int(key)==i and int(depth)==min(8,layer),'layer')
        if i>=36:
            t,j,v=next(cursor).split()
            ensure(t=='TERMINAL' and int(j)==i and int(m)==0,'atom')
            atoms[i]=int(v)
        else:
            ensure(int(m)==(5 if i==0 else 1),'fanout')
            for z in range(int(m)):
                tag,j,k,fee,count=next(cursor).split()
                ensure(tag=='ACTION' and (int(j),int(k))==(i,z) and
                       int(count)==(n if i>=31 else 1),'action')
                ix=z if i==0 else (i-1)%5
                actions[layer,ix]=int(fee)
                for h in range(int(count)):
                    t,*vals=next(cursor).split()
                    successor=(1+layer*5+ix if layer<7 else 36+n*ix+h)
                    ensure(t=='OUTCOME' and list(map(int,vals))==[i,z,h,1,successor],'edge')
    ensure(next(cursor,None) is None,'suffix')
    return [dict(fees=[actions[t,k] for t in range(8)],
                 atoms=[atoms[36+k*n+h] for h in range(n)]) for k in range(5)]


def extract(path):
    r=Reader(path)
    for k in ('README_ZH.md',QUAL+'PRE_RUN_PROTOCOL_V1_ZH.md',QUAL+'qualification_score.py',
              QUAL+'qualification_reference.py',SEL+'THEORY_AND_IMPLEMENTATION_V1_ZH.md',
              SEL+'conditional_law.py',SEL+'portfolio_catalog.py',SEL+'known_image_copy.py'):
        r.raw(k)
    seal=r(OUT+'SELECTION_SEAL.json')
    audit=r(OUT+'TERMINAL_AUDIT.json')
    num=r(OUT+'NUMERIC_REVIEW.json')
    ensure(audit['passed'] and audit['current_future_never_returned_to_policy']
           and not audit['oracle_feedback'] and seal['complete'] and num['passed']
           and not audit['true_conditional_value_established'] and not audit['formal_full_setup_interval_claim'],
           'scope')
    ensure(len(seal['cases'])==len(audit['rows'])==24 and len(audit['roots'])==432,'counts')
    paths={}
    root_values=[]
    for i,(case,row) in enumerate(zip(seal['cases'],audit['rows'])):
        ensure(case['complete'] and all(row[k]==case[k] for k in ('directory','policy','request_id')),'case')
        ensure(row==r(OUT+'SCORE_%02d.json'%i),'per-path readback')
        d=OUT+row['directory']+'/'
        raw=r.raw(d+'RESULT.json')
        ensure(identity(raw)==case['result'],'seal pin')
        t=json.loads(raw)
        ensure(t['complete'] and not t['future_target_values_read'] and not t['common_problem']['future_targets_supplied'],
               'input firewall')
        ensure(t['request']['request_id']==row['request_id'] and t['policy']==row['policy'],'labels')
        ensure(all(t[k]==row[k] for k in ('setup_fee_ticks','stage_fee_ticks','native_work'))
               and t['actual_physical']==row['physical'],'billing')
        ensure(row['original_prefix']['all_shared_model_outputs_equal'] and
               row['unknown_full_past_model_error'] is None and not row['statistical_confidence_claim'],'scope')
        outputs={y['kind']+str(y['frame']):y['sha256'] for y in t['output']['entries']}
        req=paths.setdefault(row['request_id'],dict(routes={},common=t['common_problem']))
        ensure(req['common']==t['common_problem'],'different task')
        action=row['policy']
        req['routes'][action]=dict(fees=[row['setup_fee_ticks'],*row['stage_fee_ticks']],
              loss=row['losses_F64_bits'],calls=row['physical'],native=row['native_work'],
              bytes=t['logical_output_bytes'],hashes=outputs,
              scores=[row[f+'_'+v+'_decimal'] for f in ('estimated','ex_post') for v in ('generation','full_setup')])
        if action=='ndu':
            v=t['value']
            target=next(c for c in num['cases'] if c['request_id']==row['request_id'])
            ensure(t.get('full_setup_ndu_value') is None and v['full_setup_ndu_value'] is None
                   and v['true_conditional_model_error_bound'] is None,'online boundary')
            law=v['law']
            ensure(law['support_captures']==row['bank_support'] and
                   law['query_capture_id'] not in law['support_captures'] and law['counts']==[1]*law['atom_count']
                   and not law['image_variation_across_captures_used_as_future_risk'],'law')
            plans={}
            for j,native in enumerate(v['native_evidence']):
                folder=d+'native/%02d/'%j
                wire=r.raw(folder+'INPUT.tsv')
                out=r.raw(folder+'OUTPUT.tsv')
                ref=r(folder+'VALIDATION.json')
                ensure(ref['input_sha256']==native['input_sha256']==sha256(wire).hexdigest() and
                       ref['output_sha256']==native['output_sha256']==sha256(out).hexdigest() and
                       ref['native_completed_work']==native['work'],'native identity')
                for h,info in enumerate(graph(wire,law['atom_count'])):
                    name='image%d_video%d'%(j,h)
                    plans[name]=dict(**info,unquantized=target['estimates'][name],
                                    quantized=target['groups'][j]['root_action_values'][h],
                                    enclosure=v['catalog_generation_intervals_f64_bits'][name])
            ensure(len(plans)==10 and list(plans)==v['feasible_catalog_keys'] and
                   target['selected']==v['selected_key']=='image1_video4' and
                   sum(x['work'] for x in v['native_evidence'])==row['native_work'],'decisions')
            req.update(plans=plans,law={k:law[k] for k in ('cell','atom_count','image_point_mse',
                'joint_video_mse_means','joint_video_mse_covariance')})
        root_values.append([[v['argument'],v['value'],v['residual']] for v in audit['roots'][18*i:18*i+18]])
    compact=[]
    for j,comparison in enumerate(audit['comparisons']):
        req=paths[comparison['request_id']]
        common=req.pop('common')
        ensure(common['prices']['scale']==10**10 and common['prices']['resource_ticks_per_unit']==[10,1000000,10000,10]
               and common['dynamics']['profile_F64']==[1.,.02,.005,.1,4.,.03125]
               and not common['terminal_score']['image_is_future_prediction'],'profile')
        lookup=req['routes']['ndu']['hashes'].copy()
        for tag,x in req['routes'].items():
            for k,h in x.pop('hashes').items():
                if k=='image3' and tag=='known_image_copy_and_video':continue
                ensure(h==lookup[k],'output prefix')
        req.update(request=comparison['request_id'],comparison=comparison)
        compact.append(req)
    maps=[(z['request_id'],z['policy']) for z in audit['rows']]
    return dict(snapshot=HEAD,base=BASE,sources=r.pins,cases=compact,root_order=maps,roots=root_values)


if __name__=='__main__':
    print(json.dumps(extract(sys.argv[1]),sort_keys=True,indent=1))
