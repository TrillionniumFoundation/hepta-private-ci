"""Offline checks on two historical receipts. No PyTorch, original text or model bytes."""
from pathlib import Path
from hashlib import sha256
import base64
import json
import math
import zlib

HOME=Path(__file__).resolve().parent
PROGRAM='3f08c678fb8f0ef7380418f8dd1359d5feea292bf750fcd44c3607c25a98ced2'
PREVIOUS='1e0138eaebf239e5329997d1bfefc1482400188f65357742812d2e4c03270df8'
D={'PLAN488.md':'9f1d001a89a92a84b7bf5825f06846b02cf7d10fdfa5ddfc4d4a1f9225639a6f',
   'same471.py':'03d0f4cd2acdc19bfa59fce8d7a514ca16d1b421bebc6ad28aced50e69519f72',
   'PLAN467.md':'e3ce718d2e9538346142971f0b3a210b0bc43cfdeb52f2e4f9175d7742476fda',
   'run442.py':'21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b',
   'editions458.json':'7139fa32ba8c8f29a433a2c18d3d71dd2a8cf5800ad5b8de5c436c7310ef559a'}
SIZES=[4096]*24+[2048]

def need(v,msg):
    if not v:
        raise ValueError(msg)

def compact(x):
    return json.dumps(x,allow_nan=False,sort_keys=True,separators=(',',':')).encode()

def sha(data):
    return sha256(data).hexdigest()

def get(paths):
    sources=[p.read_bytes().strip() for p in paths if p.exists()]
    need(sources and all(x==sources[0] for x in sources),'receipt availability')
    row=json.loads(zlib.decompress(base64.b64decode(sources[0],validate=True)))
    return row,sha(sources[0]),len(sources[0])+1

def expected_config(seed):
    # Rebuild the declared identity from fixed scalar metadata, without executing model code.
    c=dict(width=32,layers=2,input_dim=32,heads={},vocab_size=256,dt_min=.05,dt_max=1.,
           rms_eps=1e-6,initial_boundary=.5,initial_ready=.5,scan_mode='parallel',
           residual_scale=None,bias=True)
    src={'config.py':'82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e',
         'model.py':'3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3'}
    return compact(dict(schema='hepta.natural-text-time-profile.v1',profile='default',seed=seed,hcsn_config=c,
                        upstream_sha256=src,spectrum_boundary_horizons=None,spectrum_layer_circular_shift=None,
                        body_kernel_modified=False,every_parameter_trainable=True))

def shapes():
    entries=[['embedding.weight',[256,32]]]
    for i in (0,1):
        for part in ('drive','time','gate','out'):
            base='blocks.%d.%s.'%(i,part)
            entries.extend([[base+'weight',[32,32]],[base+'bias',[32]]])
    return entries+[['lm_head.weight',[256,32]],['lm_head.bias',[256]]]

def tally(versions,reads,stats):
    need(len(versions)==2 and len(reads)==len(stats)==3,'scope')
    stage_totals=[]
    for stage,read in enumerate(reads):
        v=[1,2,1][stage]
        expected=[[0,1,2],[1,1,2],[1,1,2]][stage]
        need(read['route']==[expected[i%3] for i in range(25)] and read['version']==v,'routing')
        stage_totals.append([sum(n for j,n in zip(read['route'],SIZES) if j==role) for role in range(3)])
    inventory=[]
    for j,actual in enumerate(stats):
        # Role j is absent exactly when i mod 3 == (j+1) mod 3.
        slots=[i for i in range(25) if i%3!=(j+1)%3]
        saved=b''.join(bytes.fromhex(entry['manifest']['chunks'][i]) for entry in versions for i in slots)
        n=2*len(slots)
        b=2*sum(SIZES[i] for i in slots)
        k=sum(row['route'].count(j) for row in reads)
        total=sum(x[j] for x in stage_totals)
        guess=dict(role=j,status=0,put=n,get=k,stored_B=b,fetched_B=total,inventory=sha(saved),
                   sent_to_store_B=b+37*n+5*k+5,reply_B=37*n+total+37*k+45)
        need(all(actual[key]==v for key,v in guess.items()) and actual['rss_KiB']>0,'provider')
        inventory.append(set(slots))
    need(all(len(x)<25 for x in inventory) and all(len(inventory[i]|inventory[(i+1)%3])==25 for i in range(3)),'2 of 3')
    sums={k:sum(x[k] for x in stats) for k in ('stored_B','fetched_B','put','get','sent_to_store_B','reply_B')}
    sums['wire_B']=sums['sent_to_store_B']+sums['reply_B']
    sums['overhead_B']=sums['wire_B']-sums['stored_B']-sums['fetched_B']
    need(sums['overhead_B']==74*100+42*75+50*3 and sums['wire_B']==713164,'wire totals')
    return dict(totals=sums,per_role_stored_B=[x['stored_B'] for x in stats],per_read_by_role_B=stage_totals,
                logical_B_per_version=sum(SIZES),unique_inventory_slots=[len(x) for x in inventory],
                complete_pairs=3,observed_exit_roles=[0])

def verify_history(current,old):
    old_row=next(r for r in old['runs'] if (r['name'],r['mode'],r['seed'])==('default','C',2963))
    ref={k:v for k,v in old_row.items() if k not in ('cpu_ns','wall_ns')}
    new=current['observed']
    need(ref.keys()==new.keys() and sha(compact(ref))==current['reference'],'historical reference')
    mismatches=sorted(k for k in new if compact(new[k])!=compact(ref[k]))
    need((not mismatches)==current['same_trajectory'] and current['same_selected']==(new['final']==ref['final']),'comparison')
    need(all(new[k]==ref[k] for k in ('name','mode','seed','starts','starts_prefixes','locations','canonical_xy','raw_xy')),'same input')
    need([p[0] for p in new['validation']]==[0,25,50,75,100] and
         [p[0] for p in new['train_log']]==[25,50,75,100],'logging')
    need(new['selected']==min(new['validation'],key=lambda x:x[1])[0]==100 and
         new['calls']==new['updates']==400 and new['targets']==204800 and new['parameters']==25088 and
         new['final']==new['after'] and new['whole']['target_bytes']==173278 and new['whole']['chunks']==682,'selection')
    return dict(fields=len(new),equal_fields=len(new)-len(mismatches),differences=mismatches,
                trajectory_sha256=sha(compact(new)),expected=current['reference'],
                selection_matches=current['same_selected'],validation=[v for _,v in new['validation']],
                log_points=len(new['train_log']),test=new['test'],cross_book=new['whole']['nll_nats_per_byte'])

def verify(current,old):
    need(current['schema']=='P488-v1' and current['program']==PROGRAM and current['dependencies']==D,'program')
    need(current['complete'] and current['removed'] and current['phase']==7,'completion')
    pre=current['pre']
    need(pre['source_count']==9 and pre['deterministic'] and all(pre[k]==old[k] for k in
        ('book','pins','threads','numpy','torch')),'environment')
    config=expected_config(2963)
    layout=shapes()
    need(len(layout)==current['tensors']==19 and sum(math.prod(v) for _,v in layout)==25088,'model size')
    need((sha(config),len(config))==(current['configuration'],current['configuration_B']) and
         (sha(compact(layout)),len(compact(layout)))==(current['shape'],current['layout_B']),'configuration')
    history=verify_history(current,old)
    versions=current['versions']
    manifests=[v['manifest'] for v in versions]
    need(len(manifests)==2 and manifests[0]['tensor_sha']!=manifests[1]['tensor_sha']==current['observed']['final'],'two versions')
    prior=None
    for i,(man,v) in enumerate(zip(manifests,versions),1):
        need(man['schema']=='H488-v1' and man['version']==i and man['previous']==prior and man['unit']==4096 and
             man['configuration']==sha(config) and man['sources']==pre['pins'] and man['representation']=='little-f32'
             and man['shape']==current['shape'] and man['size']==sum(SIZES),'binding')
        need(len(man['chunks'])==25 and all(len(bytes.fromhex(c))==32 for c in man['chunks']+[man['tensor_sha']]),'components')
        prior=sha(compact(man))
        need(prior==v['pin'] and v['bytes']==len(compact(man)) and v['put_ns']>0,'manifest')
    body_changed=[a!=b for a,b in zip(*(v['chunks'] for v in manifests))]
    readers=current['reads']
    controls=current['controls']
    need(len(set(controls))==len(controls)==2 and current['retained']==[controls[0]]*2,'controls')
    costs=tally(versions,readers,current['stores'])
    times=[]
    for v,x in zip([1,2,1],readers):
        need(x['prediction']==controls[v-1] and x['loaded']==manifests[v-1]['tensor_sha'] and
             x['read_bytes']==sum(SIZES) and x['validation']==history['validation'][v+2],'readback')
        t=[x[k] for k in ('fetch_ns','strict_load_ns','first_output_ns','from_request_ns','checked_switch_ns')]
        need(min(t)>0 and sum(t[:3])==t[3]<t[4],'timing')
        times.append(t)
    peaks=[current['fit_peak_KiB']]+[x['peak_KiB'] for x in readers]+[current['peak_KiB']]
    need(peaks==sorted(peaks) and min(peaks)>0,'peak')
    return dict(training=history,layout=dict(configuration=sha(config),configuration_B=len(config),layout_B=len(compact(layout)),
                version_manifest_B=[x['bytes'] for x in versions],state_sha256=[x['tensor_sha'] for x in manifests],
                changed_components=sum(body_changed),changed_component_B=sum(n for n,c in zip(SIZES,body_changed) if c)),
                traffic=costs,timing=dict(fields=['fetch','strict_load','first_output','fetch_through_first','fetch_through_validation_and_switch'],
                ns=times,put_ns=[v['put_ns'] for v in versions],fit_cpu_ns=current['fit_cpu_ns'],fit_wall_ns=current['fit_wall_ns'],
                trial_wall_ns=current['total_wall_ns'],main_peak_KiB=peaks,child_peak_KiB=[x['rss_KiB'] for x in current['stores']]),
                outputs=dict(verified_new_readers=len(readers),verified_retained_reads=len(current['retained']),
                scalars_per_read=8*256*256,prediction_sha256=controls,validation_targets_per_read=26149),
                original_inputs_or_weights_read_here=False)

def run():
    need(sha((HOME/'hot488.py').read_bytes())==PROGRAM and sha((HOME/'PLAN488.md').read_bytes())==D['PLAN488.md'],'pinned files')
    old,pin,_=get([HOME.parent/w/'host2963.b64' for w in ('work471','recap471')])
    need(pin==PREVIOUS,'earlier')
    current,receipt,size=get([HOME/'hot488.b64',HOME.parent/'recap488/hot488.b64'])
    need(size<16000,'stdout cap')
    return dict(verify(current,old),receipt=receipt,stdout_B=size,prior=pin)

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
