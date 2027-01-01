"""Select one WAIT target by exact two-law reachable improvement potential."""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import gzip, hashlib, importlib.util, json, resource, struct, time, traceback, zipfile
ROOT = Path(__file__).resolve().parent

def need(ok, message):
    if not ok:
        raise ValueError(message)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def jb(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def file_pin(path):
    h=hashlib.sha256();size=0
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):
            h.update(b);size+=len(b)
    return {"bytes":size,"sha256":h.hexdigest()}

def main():
    wall,cpu=time.monotonic(),time.process_time()
    protocol_raw=(ROOT/'SCAN_PROTOCOL.json').read_bytes();p=json.loads(protocol_raw)
    out=Path(p['output']);out.mkdir(parents=True,exist_ok=False)
    result={'completed':False,'protocol':pin(protocol_raw),'new_parent_actor_calls':0,'new_training':0,'fresh_worlds':0}
    count=defaultdict(int)
    try:
        for path,identity in p['inputs'].items():need(file_pin(path)==identity,'input pin '+path)
        spec=importlib.util.spec_from_file_location('core',p['core']);core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
        cases=json.loads(Path(p['index']).read_bytes())['cases']
        output_pins={r['path']: {k:r[k] for k in ('bytes','sha256')} for r in json.loads(Path(p['previous_outputs']).read_bytes())}
        targets=[];flags=bytearray();case_rows=[];global_start=0
        with zipfile.ZipFile(p['world_archive']) as worlds,zipfile.ZipFile(p['e6_archive']) as parents:
            for case in cases:
                cid,n=case['case_id'],case['states'];ordinal=case['ordinal']
                raw=worlds.read(case['world_entry']);need(pin(raw)==case['world_pin'],'world pin')
                world=json.loads(gzip.decompress(raw))
                raw=parents.read(case['e6_actions_entry']);need(pin(raw)==case['e6_actions_pin'],'action pin');actions=raw
                raw=parents.read(case['e6_forward_entry']);need(pin(raw)==case['e6_forward_pin'],'forward pin');forward=raw
                x_path=Path(p['previous_bulk'])/(str(ordinal).zfill(3)+'_'+cid)/'X85.f64le.gz'
                raw=x_path.read_bytes();need(pin(raw)==output_pins[str(x_path)],'feature pin');xs=gzip.decompress(raw)
                need(len(xs)==n*680,'complete85 features')
                advantages={};occupancies={};lawrows={}
                for name in ('independent','learned'):
                    law=core.parse_law(world['raw_laws'][name],world['states'],world['masks'])
                    vrow=case['e6_values'][name];raw=parents.read(vrow['entry']);need(pin(raw)==vrow['pin'],'value pin')
                    values=list(map(F,json.loads(gzip.decompress(raw))['values_exact']))
                    count['prior_teacher_value_words_consumed']+=n
                    occupancy=[F(0)]*n;occupancy[0]=F(1);adv=[]
                    for i,a in enumerate(actions):
                        if a in (0,4,5):expected=law['rewards'][i][a]
                        else:
                            expected=sum((prob*(values[child]-fee) for prob,child,fee in law['edges'][i][a]),F(0))
                            for prob,child,fee in law['edges'][i][a]:
                                occupancy[child]+=occupancy[i]*prob;count['occupancy_edges']+=1
                        need(expected==values[i],'stored E6 Bellman identity')
                        count['exact_E6_Bellman_equalities']+=1
                        if world['masks'][i][1]:
                            gain=sum((prob*(values[child]-fee) for prob,child,fee in law['edges'][i][1]),F(0))-values[i]
                            adv.append(gain);count['WAIT_advantage_rows']+=1
                            if a==1:need(gain==0,'parent WAIT zero advantage')
                        else:adv.append(None)
                    advantages[name]=adv;occupancies[name]=occupancy
                    lawrows[name]={'WAIT_advantage_exact':[None if v is None else str(v) for v in adv],
                                   'E6_root_occupancy_exact':list(map(str,occupancy))}
                    count['exact_occupancy_forward_passes']+=1
                harmful=eligible=safe_changeable=0
                for i,a in enumerate(actions):
                    legal=world['masks'][i][1];flag=int(legal)|(2 if a==1 else 0)
                    aa=[advantages[l][i] for l in ('independent','learned')]
                    dd=[occupancies[l][i] for l in ('independent','learned')]
                    if legal and a!=1:
                        if min(aa)<0:flag|=4;harmful+=1
                        else:flag|=8;safe_changeable+=1
                        if min(aa)>0 and min(dd)>0:
                            flag|=16;eligible+=1
                            gains=[v*d for v,d in zip(aa,dd)];score=min(gains)
                            q=struct.unpack('<6d',forward[i*400:i*400+48]);gap=q[a]-q[1]
                            need(gap>=0,'legal parent Q-gap')
                            targets.append({'case_id':cid,'ordinal':ordinal,'state':i,'global_row':global_start+i,
                                            'parent_action':a,'score_exact':str(score),'score_display':float(score),
                                            'root_gain_exact':list(map(str,gains)),'advantage_exact':list(map(str,aa)),
                                            'occupancy_exact':list(map(str,dd)),'Q_gap':gap,
                                            'x85_sha256':hashlib.sha256(xs[i*680:(i+1)*680]).hexdigest()})
                    flags.append(flag)
                with (out/(str(ordinal).zfill(3)+'_'+cid+'.json.gz')).open('xb') as f:f.write(gzip.compress(jb(lawrows),mtime=0))
                case_rows.append({'case_id':cid,'ordinal':ordinal,'global_start':global_start,'states':n,
                                  'harmful_WAIT_changeable_states':harmful,'safe_WAIT_changeable_states':safe_changeable,
                                  'strict_dual_positive_reachable_targets':eligible})
                global_start+=n;count['worlds']+=1
        targets.sort(key=lambda r:(-F(r['score_exact']),r['ordinal'],r['state']))
        need(global_start==76984 and len(targets)>0,'complete scan and nonempty fixed selection')
        with (out/'FLAGS.u8').open('xb') as f:f.write(flags)
        with (out/'ALL_TARGETS.json').open('xb') as f:f.write(jb(targets))
        with (out/'CASE_INDEX.json').open('xb') as f:f.write(jb(case_rows))
        result.update(completed=True,selected_target=targets[0],target_count=len(targets),
                      harmful_states=sum(r['harmful_WAIT_changeable_states'] for r in case_rows),
                      safe_changeable_states=sum(r['safe_WAIT_changeable_states'] for r in case_rows),
                      flags=pin(flags),classification='bit0 WAIT legal; bit1 parent WAIT; bit2 harmful any law; bit3 safe both laws; bit4 strict positive reachable both laws',
                      selection='one globally greatest exact min_l occupancy_E6,l * advantage_l, then ordinal and state',
                      counts=dict(count),core_counts=dict(core.COUNTS))
    except BaseException as e:result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    with (out/'RESULT.json').open('xb') as f:f.write(jb(result))
    print(json.dumps(result))
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())
