"""Read original177 only, solve the fixed parent-centred directional surrogate."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import json
import re
from affine_regions import UNIT, safe_regions, intersect_unions, largest_binary64, encode
from dyadic_direction import words, direction, slopes, construct, qualification
from input_io import need, read, unique, expand, pin


def rational(text):
    need(type(text) is str and len(text) <= 5000 and re.fullmatch('-?[0-9]+(/[1-9][0-9]*)?', text), 'exact rational text')
    result = F(text)
    need(str(result) == text and max(result.numerator.bit_length(), result.denominator.bit_length()) <= 8192, 'canonical bounded rational')
    return result


def manifest(rows):
    need(type(rows) is list and len(rows) <= 1024, 'bounded manifest')
    result = {}
    for row in rows:
        need(set(row) == {'name', 'bytes', 'sha256'} and row['name'] not in result and
             not row['name'].startswith('/') and '..' not in Path(row['name']).parts, 'unique relative member')
        result[row['name']] = row
    return result


def original_terminal(status_wrapper, log_wrapper, job, length):
    parsed = []
    for wrapper in (status_wrapper,log_wrapper):
        need(wrapper['status']=='fulfilled' and wrapper['value'].get('isError') is False, 'original tool success')
        texts = [x['text'] for x in wrapper['value']['content'] if x['type']=='text']
        need(len(texts)==1, 'one original JSON result')
        parsed.append(unique(texts[0].encode()))
    status, logs = parsed
    need(status['job_id']==logs['job_id']==job and status['state']=='succeeded' and status['exit_code']==0 and
         status['output_durable'] is True and status['output_complete'] is True and
         status['terminal_publication_confirmed'] is True and status['timed_out'] is False and
         status['cancelled'] is False, 'original durable completed event')
    for stream, size in (('stdout',length),('stderr',0)):
        row=logs[stream]
        need(status['log_bytes'][stream]==dict(seen=size,stored=size) and
             status['log_synced'][stream] is True and status['log_truncated'][stream] is False and
             status['log_errors'][stream] is None and
             row['offset']==0 and row['next_offset']==row['size']==size and row['eof'] is True and
             len(bytes.fromhex(row['bytes_hex']))==size and
             bytes.fromhex(row['bytes_hex'])==row['text'].encode(), 'complete original raw log')
    need(unique(bytes.fromhex(logs['stdout']['bytes_hex']))['complete'] is True, 'original science completion')


def bind(protocol, allowed, log):
    data = {key: unique(read(ref, allowed, log)) for key, ref in protocol['metadata_inputs'].items()}
    rm, gm = manifest(data['reward_manifest']), manifest(data['gate_manifest'])
    original_terminal(data['reward_H_status'],data['reward_H_log'],'1a29c7e04a3-d253-863b',299)
    need(len(data['gate_H_original'])==2, 'complete risk H receipt pair')
    original_terminal(*data['gate_H_original'],'1a29cd68e17-d253-8dc9',201)
    for role, name, owner in (('reward_result','RESULT.json',rm), ('reward_case_index','CASE_INDEX.json',rm),
                               ('gate_result','RESULT.json',gm), ('gate_case_index','CASE_INDEX.json',gm),
                               ('global_eta','GLOBAL_PARENT_THRESHOLD.json',gm), ('binding','PARAMETER_BINDING.json',rm)):
        need(owner[name] == dict(name=name, **{k: protocol['metadata_inputs'][role][k] for k in ('bytes','sha256')}), 'metadata manifest binding')
    need(data['reward_result']['complete'] is True and data['gate_result']['complete'] is True and
         data['gate_result']['statistics']['states'] == 76984 and
         data['global_eta']['parent_optimal_threshold_confirmed'] is True and
         data['global_eta']['threshold'] == data['gate_result']['common_parent_optimal_eta'], 'completed source identities')
    need(data['selection']['worlds'] == 177 and data['selection']['states'] == 76984, 'original selection identity')
    need(data['qualification']['complete'] is True and data['qualification']['counts']['exact_families'] == 5832 and
         data['qualification']['counts']['box_corner_checks'] == 19840 and data['qualification']['actual_checkpoints'] == 0, 'completed interval qualification')
    need(data['qualification_execution']['exit_code'] == 0 and data['qualification_execution']['chunk_id'] == 'd6ab6f', 'original qualification process identity')
    summary=unique(data['qualification_execution']['output'].encode())
    need(summary['complete'] is True and summary['result']=={k:protocol['metadata_inputs']['qualification'][k] for k in ('bytes','sha256')} and
         summary['counts']==data['qualification']['counts'], 'original qualification result bytes binding')
    cases = []
    need(len(data['selection']['cases']) == len(data['gate_case_index']) == len(data['reward_case_index']) == 177, 'complete three source axes')
    for i, (selected, gate, reward) in enumerate(zip(data['selection']['cases'], data['gate_case_index'], data['reward_case_index'])):
        prefix = f'development_{i:03d}'
        need(all(gate[key] == selected[key] for key in ('ordinal','case_id','split','states')) and
             selected['ordinal'] == i and selected['group'] == 'development177' and selected['output_name'] == prefix and
             reward == rm[prefix+'/OWN_SAFE_INPUTS.json.gz'] and gate['output'] == gm[prefix+'_RISK_GATE.json.gz'], 'original177 ordered axis')
        case = {key: selected[key] for key in ('ordinal','case_id','split','states','group','output_name')}
        need(type(case['states']) is int and 0 < case['states'] <= 5461, 'state cap')
        refs = {}
        for role, root, row in (
                ('law',protocol['reward_root'],reward), ('hidden',protocol['reward_root'],rm[prefix+'/H48.f64le.gz']),
                ('scores',protocol['reward_root'],rm[prefix+'/PARENT_Q6.f64le.gz']),
                ('parent',protocol['reward_root'],rm[prefix+'/PARENT_ACTIONS.u8']),
                ('gate',protocol['gate_root'],gate['output'])):
            refs[role] = dict(path=str(Path(root)/row['name']), **{k:row[k] for k in ('bytes','sha256')})
            allowed.add(refs[role]['path'])
        case['refs'] = refs
        cases.append(case)
    need(sum(c['states'] for c in cases) == 76984 and len({c['case_id'] for c in cases}) == 177, 'unique complete state population')
    need(Counter(c['split'] for c in cases) == dict(old=1,train=16,validation=16,iid=72,ood=72), 'original split population')
    bodies = []
    for name in ('PARENT_BODY196.f64le','REFERENCE_BODY196.f64le'):
        ref = dict(path=str(Path(protocol['reward_root'])/name), **{k:rm[name][k] for k in ('bytes','sha256')})
        allowed.add(ref['path'])
        bodies.append(read(ref,allowed,log))
    return data, cases, bodies


def run(protocol, allowed, log, writer, budget):
    synthetic = qualification()
    writer.json('DIRECTIONAL_ARITHMETIC_QUALIFICATION.json',synthetic)
    need(not allowed and not log, 'synthetic qualification before actual input release')
    allowed.update(ref['path'] for ref in protocol['metadata_inputs'].values())
    data, cases, bodies = bind(protocol,allowed,log)
    parent_raw, reference_raw = bodies
    parameter = direction(parent_raw,reference_raw)
    need(pin(parent_raw) == data['binding']['parent_body'] and pin(reference_raw) == data['binding']['reference_body'] and
         str(parameter['rho']) == data['binding']['rho_squared_exact'] and
         str(parameter['norm']) == data['binding']['reference_delta_norm_squared'] and
         list(map(str,parameter['delta'])) == data['binding']['reference_delta_exact'], 'actual direction/body binding')
    global_parts = [UNIT]
    totals = Counter()
    index, witnesses = [], []
    for case in cases:
        budget()
        refs, n = case['refs'], case['states']
        law = unique(expand(read(refs['law'],allowed,log)))
        gate = unique(expand(read(refs['gate'],allowed,log)))
        hidden = words(expand(read(refs['hidden'],allowed,log)),48*n)
        scores = words(expand(read(refs['scores'],allowed,log)),6*n)
        parent = read(refs['parent'],allowed,log)
        need(law['schema'] == 'hepta.reward147.own-parent-sparse-export.v1' and
             gate['schema'] == 'hepta.common-eta-all-state-risk-action-gate.v1' and
             all(law[k] == gate[k] == case[k] for k in ('ordinal','case_id','group','split','states')) and
             gate['global_eta'] == data['global_eta']['threshold'], 'same original law/gate axis')
        need(gate['sources']['law'] == refs['law'] and gate['sources']['parent'] == refs['parent'] and
             law['feature_ref'] == case['output_name']+'/H48.f64le.gz' and
             law['parent_score_ref'] == case['output_name']+'/PARENT_Q6.f64le.gz' and
             len(parent) == len(law['masks']) == len(law['canonical_advantage']) == len(gate['rows']) == n, 'complete feature/action/source axes')
        need(pin(parent) == {k:law['input_roles']['parent_actions'][k] for k in ('bytes','sha256')}, 'parent original source identity')
        case_parts, counts, last_tightening = [UNIT], Counter(), None
        for i in range(n):
            if i % 64 == 0:
                budget()
            mask = law['masks'][i]
            need(len(mask) == 6 and all(type(x) is bool for x in mask) and mask[0] and mask[4] and mask[5], 'fixed six-action mask')
            legal = [a for a in range(6) if mask[a]]
            q = [F(x) for x in scores[6*i:6*i+6]]
            need(q[0] == 0 and q[4] == -q[5] and -1 <= q[4] <= 1, 'saved fixed decoder identity')
            chosen = min(legal,key=lambda a:(-q[a],a))
            need(parent[i] == chosen, 'original first-index parent winner')
            row = gate['rows'][i]
            bits = row['joint_safe_bits']
            need(type(bits) is int and 0 < bits < 64 and bits & (1 << chosen) and
                 not bits & ~sum(1<<a for a in legal), 'legal joint-safe bits contain parent')
            if row['advantages'] is None:
                need(row['prefix'] is None and bits == 1<<chosen, 'unreachable state retains parent only')
            else:
                need(len(row['advantages']) == 6, 'complete risk action axis')
                rebuilt = 0
                for a in range(6):
                    item = row['advantages'][a]
                    if not mask[a]:
                        need(item is None, 'illegal risk entry absent')
                        continue
                    need(type(item) is list and len(item) == 3 and item[0] == law['canonical_advantage'][i][a], 'same saved mean advantage')
                    mean, risk = rational(item[0]), rational(item[1])
                    if mean >= 0 and risk <= 0:
                        rebuilt |= 1<<a
                need(rebuilt == bits, 'exact signs reproduce joint-safe bits')
            direction_q = slopes(hidden[48*i:48*i+48],parameter['blocks'])
            affine = {a:(q[a],direction_q[a-1] if 1<=a<=3 else F(0)) for a in legal}
            safe = {a for a in legal if bits & (1<<a)}
            parts = safe_regions(affine,affine,safe)
            need(any(x.contains(F(0)) for x in parts), 'known safe parent at zero surrogate amplitude')
            next_parts = intersect_unions(case_parts,parts)
            if next_parts != case_parts:
                last_tightening=dict(ordinal=case['ordinal'],state=i,safe_actions=sorted(safe),parent=chosen,
                    affine={str(a):list(map(str,affine[a])) for a in legal},row_regions=encode(parts),
                    case_before=encode(case_parts),case_after=encode(next_parts))
                if len(witnesses)<32:
                    witnesses.append(last_tightening)
            case_parts = next_parts
            counts.update(states=1,legal_actions=len(legal),safe_actions=len(safe),directional_dots=3,integer_multiplications=147)
        global_parts = intersect_unions(global_parts,case_parts)
        need(any(x.contains(F(0)) for x in global_parts), 'complete safe zero intersection')
        output = writer.json(case['output_name']+'_REGIONS.json',dict(
            ordinal=case['ordinal'],case_id=case['case_id'],split=case['split'],counts=dict(counts),
            case_regions=encode(case_parts),global_regions_after=encode(global_parts),
            last_tightening=last_tightening,source_refs=refs))
        index.append(output)
        totals.update(counts)
        del law,gate,hidden,scores,parent
    need(totals['states']==76984 and totals['legal_actions']==289166 and totals['safe_actions']==106996 and
         totals['directional_dots']==230952 and totals['integer_multiplications']==11316648, 'complete fixed arithmetic axis')
    need(len(log)==protocol['inputs']['metadata_files']+protocol['inputs']['science_file_reads']==901 and
         sum(row['bytes'] for row in log)==protocol['inputs']['total_pinned_input_bytes']==35809034,
         'complete and only fixed 14 metadata plus 887 saved-payload reads')
    alpha = largest_binary64(global_parts)
    need(alpha is not None and 0 <= alpha <= 1, 'parent point guarantees representable amplitude')
    body, candidate = construct(alpha,parameter,parent_raw,reference_raw)
    candidate['body'] = writer.save('PROPOSED_BODY196.f64le',body)
    writer.json('FIRST_32_TIGHTENING_WITNESSES.json',witnesses)
    writer.json('CASE_INDEX.json',index)
    return dict(complete=True,counts=dict(totals),worlds=177,global_regions=encode(global_parts),
        selected=candidate,parent_body=pin(parent_raw),reference_body=pin(reference_raw),
        synthetic_directional_qualification=synthetic,actual_BLAS_head_calls=0,Actor=0,hidden_reconstruction=0,
        DP=0,LP=0,PMF=0,gradient_steps=0,new_worlds=0,independent_law_reads=0,
        all_worlds_previously_exposed=True,producer_validation_required=True,production_admitted=False,
        scope='Exact parent-centred affine surrogate only; selected serialized parameters are an unverified proposal.')
