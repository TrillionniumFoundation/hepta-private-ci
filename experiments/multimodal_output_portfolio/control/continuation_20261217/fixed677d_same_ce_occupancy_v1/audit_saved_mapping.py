"""Saved-byte/Fraction LP mapping only: no model, codec, exp/log or solver."""
import hashlib
import io
import json
import lzma
from pathlib import Path
import struct
import zipfile
from fractions import Fraction as F

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp')
OUT = BASE / 'same_ce_occupancy_lp_v1'
CHECKS = []

def need(test, name):
    CHECKS.append({'name': name, 'passed': bool(test)})
    if not test:
        raise ValueError(name)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {'bytes': len(raw), 'sha256': sha(raw),
            'git_blob': hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}

def q(pair):
    return F(int(pair[0]), int(pair[1]))

def pair(x):
    x = F(x)
    return [str(x.numerator), str(x.denominator)]

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def history_bytes(pieces):
    return b''.join(len(p).to_bytes(8, 'big')+p for p in pieces)

def row(terms):
    return [[j, *pair(v)] for j, v in sorted(terms.items()) if v]

def dot(terms, x):
    return sum((v*x[j] for j, v in terms.items()), F(0))

def main():
    compressed = (BASE/'originals_59_failed_prefix.zip.xz').read_bytes()
    need(len(compressed) == 3961184 and sha(compressed) ==
         '27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130', 'fixed failed59 XZ')
    dec = lzma.LZMADecompressor(memlimit=64 << 20)
    raw = dec.decompress(compressed, max_length=23360176)
    need(dec.eof and not dec.unused_data and len(raw) == 23360175 and sha(raw) ==
         'ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67', 'fixed complete ZIP')
    z = zipfile.ZipFile(io.BytesIO(raw))
    infos = z.infolist()
    need(len(infos) == 59 and len({i.filename for i in infos}) == 59, 'unique59 namespace')
    manifest_raw = z.read('ARTIFACT_MANIFEST.json')
    need(sha(manifest_raw) == '0bb08a33046c930f7ef71852085eba1eb05a2f15e6c1477806636dbabcb29037', 'fixed original manifest')
    manifest = json.loads(manifest_raw)
    files = {v['name']: v for v in manifest['files']}
    need(len(files) == 58 and set(files) | {'ARTIFACT_MANIFEST.json'} == {i.filename for i in infos}, 'manifest namespace')
    reads = {}
    def original(name):
        b = z.read(name)
        need(len(b) == files[name]['bytes'] and sha(b) == files[name]['sha256'], 'original:'+name)
        reads[name] = pin(b)
        return b
    source_pins = {n: pin(original('source_originals/'+n))
                   for n in ('tree.py', 'legacy_model.py', 'codec.py', 'interval.py')}
    checkpoint = original('checkpoints/proposed.f32le')
    need(sha(checkpoint) == '677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8', 'current677d')
    carrier = json.loads((BASE/'shared_audio_50551487672_independent/pass_03/verified_originals/input.original.json').read_bytes())
    fixed = {}
    for key, wanted in {
        'run_bound': '1de736ef6ed62ee9698109c0ee776c5415b4a456d13091b880b39bd315a90ef1',
        'recovery_quality': 'b71d16562c59a7ada34b606ce1b22bd86027080c37c50abc5aa395c7644cb252',
        'recovery_functional': '329a745282cf285bd9e86008fc159d3ba45ef2ff4f88d7d17adf18e6d08e7481',
    }.items():
        b = carrier['embedded_originals'][key].encode()
        need(sha(b) == wanted, 'fixed embedded:'+key)
        reads['embedded/'+key] = pin(b)
        fixed[key] = json.loads(b)
    floors = fixed['run_bound']['generator_continuation']['quality_floors']
    need(floors == fixed['recovery_quality']['fixed_floors'], 'same old32 floor origin')
    need(floors['checkpoint_sha256'] == '95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2', 'floor95899 not current677d')
    variables, x0, equations, inequalities, leafmap, objective = [], [], [], [], [], []
    contexts, nodes, aliases, all_atoms, root_keys = [], {}, [], [], []
    def index(c, h, a):
        return 45*c+5*h+a
    for c in range(8):
        t = json.loads(original(f'train_candidate/tree_{c:02d}.json'))
        bundle = original(f'train_candidate/tree_{c:02d}.payloads.bin')
        ps, ns, ls, bs = t['payloads'], t['policy_nodes'], t['leaves'], t['first_branches']
        need(len(ps) == 76 and len(ns) == 9 and len(ls) == 73 and len(bs) == 8, f'canonical shape:{c}')
        need(t['requested_modalities'] == [True]*4 and t['root_legal_actions'] == list(range(5)), f'complete root menu:{c}')
        need(t['payloads_fully_saved'] and t['payload_storage']['count'] == 76 and not t['payload_storage']['deduplicated'], f'full raw bundle:{c}')
        need(t['payload_storage']['bundle']['sha256'] == sha(bundle) and t['payload_storage']['bundle']['bytes'] == len(bundle), f'bundle descriptor:{c}')
        bodies, at = [], 0
        for j, p in enumerate(ps):
            need(t['payload_storage']['offsets'][j] == at, f'contiguous:{c}:{j}')
            b = bundle[at:at+p['bytes']]; at += p['bytes']
            need(len(b) == p['bytes'] and sha(b) == p['sha256'], f'payload SHA:{c}:{j}')
            need(p['structural_complete'] and p['decoded_valid'] and 0 <= q(p['quality']) <= 1, f'saved complete quality:{c}:{j}')
            bodies.append(b)
        need(at == len(bundle), f'exact bundle end:{c}')
        h0 = bytes.fromhex(ns[0]['state_f32_hex'])
        mask = struct.pack('<4f', 1, 1, 1, 1)
        root = (h0, mask)
        need(len(h0) == 64 and t['encoder_memory']['f32_hex'] == h0.hex(), f'root memory:{c}')
        root_keys.append(history_bytes(root))
        need(sha(root_keys[-1]) == t['initial_public_sha256'], f'root public digest:{c}')
        k = ns[0]['integer_counts']
        for h, n in enumerate(ns):
            need(n['legal_actions'] == list(range(5)) and n['completed_modalities'] == [True]*4 and n['remaining_refines'] == (2 if h == 0 else 1), f'node public menu:{c}:{h}')
            ell = n['integer_counts']
            need(len(ell) == 5 and sum(ell) == 16 and min(ell) >= 1, f'D16 minmass:{c}:{h}')
            if h:
                a = (h-1)//2
                key = history_bytes(root+(bytes([a]), bodies[4+9*(h-1)]))
                need(sha(key) == bs[h-1]['public_key'] and bs[h-1]['first_action'] == a, f'full child history:{c}:{h}')
                reach = F(k[a], 32)
            else:
                key, reach = root_keys[-1], F(1)
            need(sha(key) == n['public_history_sha256'], f'node history digest:{c}:{h}')
            if key in nodes:
                old_c, old_h, old_n = nodes[key]
                need(old_c == c and h and old_h and (h-1)//2 == (old_h-1)//2, f'alias has fixed equal incoming reach:{c}:{h}')
                need(n == old_n, f'alias full saved node:{c}:{h}')
                aliases.append({'context': c, 'node': h, 'representative': old_h, 'public_sha256': sha(key), 'raw_history_bytes': len(key)})
                for a in range(5):
                    equations.append({'kind': 'alias', 'terms': row({index(c,h,a):F(1),index(c,old_h,a):F(-1)}), 'rhs': pair(0)})
                for b in range(4):
                    for sign in range(2):
                        old_leaf = ls[2+9*(old_h-1)+2*b+sign]
                        new_leaf = ls[2+9*(h-1)+2*b+sign]
                        need([bodies[j] for j in old_leaf['payload_ids']] == [bodies[j] for j in new_leaf['payload_ids']]
                             and old_leaf['reward_q32_raw'] == new_leaf['reward_q32_raw'], f'alias fixed continuation:{c}:{h}:{b}:{sign}')
            else:
                nodes[key] = (c,h,n)
            flow = {index(c,h,a):F(1) for a in range(5)}
            if h:
                flow[index(c,0,(h-1)//2)] = F(-1,2)
            equations.append({'kind': 'flow', 'terms': row(flow), 'rhs': pair(1 if h == 0 else 0)})
            for a in range(5):
                j = index(c,h,a)
                variables.append({'index':j,'context':c,'node':h,'action':a})
                x0.append(reach*F(ell[a],16))
                mm = {j:F(1)}
                if h:
                    mm[index(c,0,(h-1)//2)] = F(-1,32)
                inequalities.append({'kind':'minmass','terms':row(mm),'rhs':pair(F(1,16) if h==0 else 0)})
                objective.append([])
        qrows = [{}, {}, {}, {}]
        for ell, leaf in enumerate(ls):
            if ell == 0:
                h, a, chance, path = 0, 4, F(1), ['STOP']
            else:
                r, offset = divmod(ell-1,9); h = 1+r
                first, sigma = r//2, (-1,1)[r%2]
                a, chance = (4,F(1)) if offset == 0 else ((offset-1)//2,F(1,2))
                path = [first,sigma,'STOP'] if offset == 0 else [first,sigma,a,(-1,1)[(offset-1)%2]]
            j = index(c,h,a)
            need(leaf['path'] == path and x0[j]*chance == F(leaf['count'],1024), f'leaf probability mapping:{c}:{ell}')
            need(leaf['structural_complete'] and leaf['terminal_status']=='complete' and leaf['count']>0, f'positive complete leaf:{c}:{ell}')
            qs = [q(ps[p]['quality']) for p in leaf['payload_ids']]
            joint = sum(qs,F(0))/8+min(qs)/2
            fee = F(8+5*leaf['depth']+1+(leaf['depth']<2),64)
            need(joint==q(leaf['quality']) and fee==q(leaf['fee']) and joint-fee==q(leaf['reward']), f'saved rational reward relation:{c}:{ell}')
            need(round((joint-fee)*(1<<32))==leaf['reward_q32_raw'], f'saved Q32 relation:{c}:{ell}')
            for m in range(4): qrows[m][j] = qrows[m].get(j,F(0))+chance*qs[m]
            lid = len(leafmap)
            leafmap.append({'index':lid,'context':c,'leaf':ell,'path':path,'variable':j,'chance':pair(chance),'reward_q32_raw':leaf['reward_q32_raw'],'quality':list(map(pair,qs))})
            objective[j].append([lid,*pair(chance/8)])
            all_atoms.append({'count':leaf['count'],'reward_q32_raw':leaf['reward_q32_raw'],'continuation_f64_bits':'0000000000000000'})
        frow = floors['rows'][c]
        need(frow['video_id']==t['video_id'], f'floor context identity:{c}')
        means = [dot(qrows[m],x0) for m in range(4)]
        for m in range(4):
            kap = q(frow['policy_law_quality_floor'][m])
            need(means[m] >= kap, f'baseline original floor:{c}:{m}')
            inequalities.append({'kind':'quality','context':c,'modality':m,'terms':row(qrows[m]),'rhs':pair(kap)})
        need(list(map(pair,means)) == fixed['recovery_quality']['candidate']['contexts'][c]['policy_weighted_quality'], f'completed recovery means:{c}')
        contexts.append({'video_id':t['video_id'],'root_history_sha256':sha(root_keys[-1]),'root_counts':k,'means':list(map(pair,means)),
                         'floors':frow['policy_law_quality_floor'],'margins':[pair(means[m]-q(frow['policy_law_quality_floor'][m])) for m in range(4)],
                         'tree_pin':reads[f'train_candidate/tree_{c:02d}.json'],'bundle_pin':reads[f'train_candidate/tree_{c:02d}.payloads.bin']})
    need(len(set(root_keys))==8, 'eight distinct FULL raw initial histories')
    need(len(variables)==360 and len(leafmap)==584 and len(x0)==360, 'fixed360/584 dimensions')
    for typ, rows in [('equality',equations),('inequality',inequalities)]:
        for j, rr in enumerate(rows):
            lhs = sum((F(int(n),int(d))*x0[col] for col,n,d in rr['terms']),F(0))
            need(lhs==q(rr['rhs']) if typ=='equality' else lhs>=q(rr['rhs']), f'baseline sparse {typ}:{j}')
    inp = original('train_candidate/interval_input.json')
    need(canonical({'eta_f64_bits':'3ff0000000000000','atoms':all_atoms})==inp, 'exact original strict input reconstruction')
    interval = json.loads(original('train_candidate/interval.json'))
    center = min(l['reward_q32_raw'] for l in leafmap)
    need(F(int(interval['center']['numerator']),int(interval['center']['denominator']))==F(center,1<<32), 'fixed common Q32 center')
    need(interval['input_sha256']==sha(inp) and interval['atom_count']==584 and interval['total_count']==8192, 'saved CE identity only')
    for l in leafmap: l['shifted_exponent_numerator_q32'] = l['reward_q32_raw']-center
    mapping={'schema':'hepta.frozen677d.same-Q32-CE.occupancy-mapping.v1','variables':variables,'baseline_occupancy':list(map(pair,x0)),
             'equalities':equations,'greater_equal_inequalities':inequalities,'objective_terms_by_variable':objective,'leaves':leafmap,
             'center_q32_raw':center,'Q':1<<32,'global_context_probability':pair(F(1,8)),
             'exponential_coefficients_computed':False,'optimizer_executed':False,'all_variables_nonnegative':True}
    mapraw=canonical(mapping)+b'\n'
    report={'schema':'hepta.frozen677d.same-CE.saved-mapping-review.v1','passed':True,'checks':CHECKS,'input_reads':reads,'source_pins':source_pins,
            'contexts':contexts,'alias_pairs':aliases,'raw_root_histories_distinct':8,'decision_occurrences':72,'full_public_history_groups':len(nodes),
            'variables':360,'flow_rows':72,'alias_rows':5*len(aliases),'quality_rows':32,'minmass_rows':360,
            'Q32_center':pair(F(center,1<<32)),'saved_current_CE_interval':interval['ce_interval'],
            'fixed_R_coefficients_read_not_exp_evaluated':True,'floor_rescored_against_targets':False,
            'model_or_codec_executed':False,'exp_or_log_executed':False,'LP_solver_executed':False,'development_read':False,
            'matrix_mapping':pin(mapraw),'actual_optimized_upper_bound':None,'new_policy_or_weights':None}
    (OUT/'MAPPING.json').write_bytes(mapraw)
    (OUT/'SAVED_DATA_REVIEW.json').write_bytes(json.dumps(report,sort_keys=True,indent=2).encode()+b'\n')
    print(json.dumps({k:report[k] for k in ('passed','variables','flow_rows','alias_rows','quality_rows','minmass_rows','full_public_history_groups')}))
    print('checks',len(CHECKS),'matrix',pin(mapraw))

if __name__=='__main__':
    main()
