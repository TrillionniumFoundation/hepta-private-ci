import ctypes,math,sys
from fractions import Fraction as F
from pathlib import Path
from event_io import need,sha,read_json,canonical,write_json,save_npz

def identity(path):
    raw=Path(path).read_bytes();return {'bytes':len(raw),'sha256':sha(raw)}

def bind_inputs(public,roots,protocol,freeze_sha):
    need(sha((public/'SOURCE_FREEZE.json').read_bytes())==freeze_sha,'Source freeze identity')
    freeze=read_json(public/'SOURCE_FREEZE.json')
    for name,expected in freeze['files'].items():
        path=(public/name).resolve();need(path.is_relative_to(public.resolve()),'Source path containment')
        need(identity(path)==expected,'Source bytes changed: '+name)
    need(sha((public/'INPUT_MANIFEST.json').read_bytes())==protocol['input_manifest_sha256'],'Input manifest identity')
    manifest=read_json(public/'INPUT_MANIFEST.json');need(len(manifest['files'])==137,'Input extent')
    seen=set();total=0
    for row in manifest['files']:
        key=(row['root'],row['path']);need(key not in seen,'Duplicate bound input');seen.add(key)
        base=roots[row['root']].resolve();path=(base/row['path']).resolve();need(path.is_relative_to(base),'Input path containment')
        expected={k:row[k] for k in ('bytes','sha256')};need(identity(path)==expected,'Input bytes changed: '+row['root']+'/'+row['path']);total+=row['bytes']
    need(total==14403511,'Input byte extent');return {'files':len(seen),'bytes':total,'all_verified':True}

def numeric_profile(np,scipy):
    from original import numeric_profile as old_profile
    p=old_profile(np);f=ctypes.CDLL(None).fegetround;f.restype=ctypes.c_int
    p.update(scipy=scipy.__version__,float_radix=sys.float_info.radix,float_mant_dig=sys.float_info.mant_dig,
             float_max_exp=sys.float_info.max_exp,active_fegetround=int(f()),fe_tonearest_linux_abi=0)
    return p

def norm_report(jc,theta,p,base,r3_result):
    t=list(map(jc.frac,theta));b=list(map(jc.frac,jc.head(base)));parent=list(map(jc.frac,p['parent']))
    q2=sum(((a-c)**2 for a,c in zip(t[:147],parent[:147])),F(0));belief2=sum(((a-c)**2 for a,c in zip(t[147:],parent[147:])),F(0))
    step2=sum(((a-c)**2 for a,c in zip(t,b)),F(0));w12=F(r3_result['fixed_W1_deletion_norm_squared_exact'])
    return {'candidate_head_norm_squared_from_parent_exact':str(q2+belief2),'candidate_head_norm_from_parent_display':math.sqrt(float(q2+belief2)),
            'candidate_Q147_norm_from_parent_display':math.sqrt(float(q2)),'fixed_R3_Belief49_norm_from_parent_display':math.sqrt(float(belief2)),
            'candidate_head_step_squared_from_R3_exact':str(step2),'candidate_head_step_from_R3_display':math.sqrt(float(step2)),
            'fixed_existing_W1_deletion_norm_squared_from_parent_exact':str(w12),
            'candidate_whole_network_norm_squared_from_parent_exact':str(q2+belief2+w12),
            'candidate_whole_network_norm_from_parent_display':math.sqrt(float(q2+belief2+w12)),
            'reference_head_norm_from_parent_display':r3_result['reference_head_norm'],
            'R3_head_norm_from_parent_display':r3_result['candidate_head_norm'],
            'reference_whole_network_norm_from_parent_display':r3_result['reference_whole_network_norm_from_parent'],
            'R3_whole_network_norm_from_parent_display':r3_result['candidate_whole_network_norm_from_parent'],
            'display_square_roots_are_not_exact_bounds':True}
