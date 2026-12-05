from __future__ import annotations
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
import argparse
import bisect
import gzip
import hashlib
import json
import os
import resource
import signal
import struct
import time

ZERO, ONE, TWO = F(0), F(1), F(2)
S = 1 << 32
COUNTS = Counter()
PINS = {}
START = time.monotonic()
CELLS = 0
NEW_BYTES = 0


def need(ok, name):
    if not ok:
        raise AssertionError(name)
    COUNTS[name] += 1


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def cell():
    global CELLS
    CELLS += 1
    need(CELLS <= 1_000_000 and time.monotonic()-START < 150, 'cell_and_wall_budget')


def read(path, pin=None, new=False):
    global NEW_BYTES
    path=Path(path)
    need(path.is_file() and not path.is_symlink(), 'regular_input')
    size=path.stat().st_size
    need(size <= 64*1024**2, 'individual_input_cap')
    raw=path.read_bytes()
    need(len(raw)==size, 'input_read_size')
    if pin:
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'], 'pinned_input_identity')
    if new and str(path) not in PINS:
        NEW_BYTES += len(raw)
        need(NEW_BYTES<=64*1024**2,'new_evidence_read_cap')
    PINS[str(path)]={'bytes':len(raw),'sha256':sha(raw)}
    return raw


def q(text):
    need(isinstance(text,str) and len(text)<=2500,'rational_text_size')
    value=F(text)
    need(max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=4096,'serialized_rational_bits')
    need(str(value)==text,'canonical_rational')
    return value


def f64_words(text,count):
    raw=bytes.fromhex(text)
    need(len(raw)==count*8,'f64_word_count')
    values=[]
    for (bits,) in struct.iter_unpack('<Q',raw):
        e=(bits>>52)&2047;m=bits&((1<<52)-1)
        need(e!=2047,'finite_f64')
        exponent=-1074 if e==0 else e-1075
        integer=m if e==0 else m+(1<<52)
        if bits>>63:integer=-integer
        values.append(F(integer)*F(2)**exponent)
    return tuple(values)


def probability(text):
    a,b=f64_words(text,2);a=max(ZERO,a);b=min(ONE,b)
    need(a<=b,'probability_box')
    return a,b


def fee(text):
    value,=f64_words(text,1)
    need(ZERO<=value<=ONE,'individual_fee_domain')
    scaled=value*S;k,r=divmod(scaled.numerator,scaled.denominator)
    rounded=k+int(2*r>scaled.denominator or (2*r==scaled.denominator and k%2))
    return F(rounded,S), rounded, abs(value-F(rounded,S))


def exact_report(value):
    n=int(value['numerator_hex'],16);e=value['binary_exponent'];d=value['denominator_u64']
    need(isinstance(e,int) and isinstance(d,int) and d>0,'native_exact_report')
    return F(n,d)*F(2)**e


class Curve:
    def __init__(self,records):
        self.rows=[tuple(q(v) for v in row) for row in records]
        need(0<len(self.rows)<=8192,'curve_length')
        previous=ZERO;last=None
        for left,right,a,m in self.rows:
            need(left==previous and left<right<=TWO,'complete_partition')
            need(-ONE<=m<=ZERO,'monotone_lipschitz')
            need(-ONE<=a+m*left<=ONE and -ONE<=a+m*right<=ONE,'curve_range')
            if last is not None:need(last[2]+last[3]*left==a+m*left,'continuous_curve')
            previous=right;last=(left,right,a,m)
        need(previous==TWO and last[2]+TWO*last[3]==-ONE,'saturated_tail')
        self.starts=[row[0] for row in self.rows]
        self.knots=[ZERO]+[row[1] for row in self.rows]

    def line(self,cost):
        need(cost>=ZERO,'nonnegative_cost')
        if cost>=TWO:return -ONE,ZERO
        row=self.rows[bisect.bisect_right(self.starts,cost)-1]
        return row[2],row[3]

    def value(self,cost):
        a,m=self.line(cost);return a+m*cost


def vertices(bounds):
    count=len(bounds)
    need(1<=count<=3 and sum(a for a,b in bounds)<=ONE<=sum(b for a,b in bounds),'simplex_nonempty')
    result=set()
    for free in range(count):
        fixed=[i for i in range(count) if i!=free]
        for choices in product([0,1],repeat=len(fixed)):
            weights=[ZERO]*count
            for i,side in zip(fixed,choices):weights[i]=bounds[i][side]
            weights[free]=ONE-sum(weights)
            if bounds[free][0]<=weights[free]<=bounds[free][1]:result.add(tuple(weights))
    need(bool(result),'simplex_vertices')
    return sorted(result)


def prove_envelope(candidate,base_knots,line_factory,maximize):
    points=sorted(set(candidate.knots)|set(base_knots))
    for left,right in zip(points,points[1:]):
        cell();mid=(left+right)/2
        a,m=candidate.line(mid);lines=line_factory(mid)
        need(bool(lines) and (a,m) in lines,'whole_interval_equals_admissible_line')
        for other_a,other_m in lines:
            for endpoint in [left,right]:
                difference=(a-other_a)+(m-other_m)*endpoint
                need(difference>=ZERO if maximize else difference<=ZERO,'whole_interval_affine_dominance')


def full_graph(response,request,prior,plan):
    audit=response['worlds'][1];rows=audit['rows'];native=prior['worlds'][3]['ndu_native_quality']
    need(len(rows)==312 and native['native_states']==312,'full_original_state_count')
    graph=hashlib.sha256(b'hepta.fit53.reference-law-full-state-graph.v1\0')
    fees=hashlib.sha256(b'hepta.ndu-cost-only.actual-fee-words.v1\0')
    scores=hashlib.sha256(b'hepta.ndu-cost-only.policy-score-action-words.v1\0')
    all_edges={};endpoints={};max_error=ZERO
    for i,row in enumerate(rows):
        need(row['native_state_index']==i and 0<=row['state']['tick']<=6,'native_row_order')
        key=bytes.fromhex(row['state_key_hex'])
        need(sha(key)==row['state_sha256'] and json.loads(key)==row['state'],'full_state_key')
        graph.update(struct.pack('<QQ',i,len(key))+key)
        graph.update(bytes.fromhex(row['reference_endpoint_f64_le_hex']))
        endpoints[i]=probability(row['reference_endpoint_f64_le_hex'])
        legal=row['legal'];need(len(legal)==6 and all(type(x)is bool for x in legal),'legal_mask')
        scores.update(struct.pack('<Q',i))
        for name,word_name in [('baseline_action','baseline_scores_f64_le_hex'),('candidate_action','candidate_scores_f64_le_hex')]:
            action=row[name];values=f64_words(row[word_name],6)
            need(action==max([a for a in range(6) if legal[a]],key=lambda a:(values[a],-a)),'original_action_tie_rule')
            scores.update(bytes.fromhex(row[word_name]))
        scores.update(struct.pack('<QQ',row['baseline_action'],row['candidate_action']))
        all_edges[i]={}
        need(all(e['action'] in (1,2,3) for e in row['branches']),'branch_action_grammar')
        for action in [1,2,3]:
            group=[e for e in row['branches'] if e['action']==action]
            need(bool(group)==legal[action] and len(group)<=3,'complete_legal_edges')
            graph.update(struct.pack('<QQ',action,len(group)));converted=[]
            for edge in group:
                child=edge['next_native_state_index'];need(0<=child<312 and rows[child]['state']['tick']>row['state']['tick'],'causal_child')
                mass=probability(edge['normalized_probability_f64_le_hex'])
                cost,integer,error=fee(edge['fee_f64_le_hex']);max_error=max(max_error,error)
                graph.update(struct.pack('<Q',child)+bytes.fromhex(edge['normalized_probability_f64_le_hex'])+bytes.fromhex(edge['fee_f64_le_hex']))
                fees.update(struct.pack('<QQQ',i,action,child)+bytes.fromhex(edge['fee_f64_le_hex'])+struct.pack('<Q',integer))
                converted.append((child,cost,mass))
            if converted:vertices([m for _,_,m in converted])
            all_edges[i][action]=converted
    need(graph.hexdigest()==plan['environment_graph_sha256']==audit['environment_graph_sha256']==native['environment_graph_sha256'],'complete_graph_digest')
    need(fees.hexdigest()==native['fee_conversion_sha256'],'complete_fee_digest')
    need(scores.hexdigest()==native['policy_score_action_words_sha256'],'complete_score_digest')
    need(max_error==exact_report(native['maximum_individual_fee_conversion_error']) and max_error<=F(1,2*S),'individual_fee_error')
    seen={6};queue=[6]
    for index in queue:
        for group in all_edges[index].values():
            for child,_,_ in group:
                if child not in seen:seen.add(child);queue.append(child)
    need(sorted(seen)==plan['reachable_native_indices'] and len(seen)==62,'independent_complete_successor_closure')
    return rows,endpoints,all_edges,sorted(seen),native


def main(source,output,expected_plan,expected_checker):
    global START
    START=time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(120,125))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('fixed audit deadline')))
    signal.alarm(150)
    own=read(Path(__file__))
    need(sha(own)==expected_checker,'explicit_checker_identity')
    plan_raw=read(source/'PLAN.json');need(sha(plan_raw)==expected_plan,'producer_plan')
    plan=json.loads(plan_raw)
    inputs={name:read(pin['path'],pin) for name,pin in plan['inputs'].items()}
    request,response,prior=[json.loads(inputs[n]) for n in ['request','response','prior_native_result']]
    need(response['request_sha256']==sha(inputs['request']),'request_raw_identity')
    need(response['source_identity']['implementation_sha256']==plan['reader_implementation_sha256']==request['expected_implementation_sha256'],'original_reader_identity')
    for field,key in [('original_sha256','original_json'),('candidate_sha256','candidate_json'),('environment_reference_sha256','environment_reference_json')]:
        need(response[field]==plan[field]==sha(request[key].encode()),'original_model_reference_identity')
    need(len(request['worlds'])==len(response['worlds'])==2 and response['quality']['complete_requested_cohort_evaluated'] is True,'original_complete_cohort')
    public=request['worlds'][1];audit=response['worlds'][1]
    need(sha(public['public_json'].encode())==plan['public_sha256']==public['expected_public_sha256']==audit['public_sha256'],'original_public_world')
    need(audit['world_id']==plan['world_id']=='train_fit53_0003','original_world_id')
    rows,endpoints,edges,reachable,native=full_graph(response,request,prior,plan)
    result=json.loads(read(source/'output/RESULT.json',new=True))
    need(result['status']=='EXACT_CONSTRUCTION_COMPLETED' and result['inputs_unchanged'] is True and result['plan_sha256']==expected_plan,'producer_complete_identity')
    graph_slice=json.loads(read(result['graph_slice']['path'],result['graph_slice'],new=True))
    need(graph_slice['rows']==[rows[i] for i in reachable] and graph_slice['native_ndu_digest_record']==native,'slice_matches_complete_original')
    manifest=json.loads(read(result['state_curves_manifest']['path'],result['state_curves_manifest'],new=True))
    need(len(manifest['states'])==62,'state_curve_file_count')
    curves={};records={};seen=set()
    for pin in manifest['states']:
        record=json.loads(read(pin['path'],pin,new=True));i=record['native_state_index']
        need(i in reachable and i not in seen,'unique_curve_state');seen.add(i)
        need(record['state_sha256']==rows[i]['state_sha256'] and record['legal']==rows[i]['legal'],'curve_state_binding')
        legal=[a for a in range(6) if rows[i]['legal'][a]]
        need(set(record['actions'])==set(map(str,legal)),'all_legal_q_curves')
        table={12:Curve(record['lower_V']),13:Curve(record['upper_V'])}
        for a in legal:
            table[a]=Curve(record['actions'][str(a)]['lower_Q']);table[6+a]=Curve(record['actions'][str(a)]['upper_Q'])
        curves[i]=table;records[i]=record
    all_widths={};total_segments=0
    for i in sorted(reachable,key=lambda k:(rows[k]['state']['tick'],k),reverse=True):
        table=curves[i];legal=[a for a in range(6) if rows[i]['legal'][a]]
        for action in legal:
            for side in [0,1]:
                target=table[action+6*side]
                if action in (0,4,5):
                    low,high=endpoints[i]
                    correct=(1-high if side==0 else 1-low) if action==4 else (low if side==0 else high)
                    def term(c):
                        return [(ZERO,-ONE) if c<1 else (-ONE,ZERO)] if action==0 else [(2*correct-1,-correct)]
                    prove_envelope(target,[ZERO,ONE,TWO],term,True)
                else:
                    group=edges[i][action];points={ZERO,TWO}
                    for child,cost,_ in group:points.update(k-cost for k in curves[child][12+side].knots if ZERO<k-cost<TWO)
                    points_on_simplex=vertices([mass for _,_,mass in group])
                    def lines(c):
                        shifted=[]
                        for child,cost,_ in group:
                            a,m=curves[child][12+side].line(c+cost);shifted.append((a+m*cost,m))
                        return [(sum(w*a for w,(a,m) in zip(weights,shifted)),sum(w*m for w,(a,m) in zip(weights,shifted))) for weights in points_on_simplex]
                    prove_envelope(target,points,lines,bool(side))
        for side in [0,1]:
            options=[table[a+6*side] for a in legal]
            prove_envelope(table[12+side],[k for c in options for k in c.knots],lambda c:[v.line(c) for v in options],True)
        points=sorted(set(table[12].knots)|set(table[13].knots))
        gaps=[table[13].value(c)-table[12].value(c) for c in points]
        need(min(gaps)>=ZERO,'lower_upper_order')
        maximum=max(gaps);all_widths[i]=maximum
        need(q(records[i]['uniform_regret_enclosure_width'])==maximum,'state_uniform_regret_width')
        witness=q(records[i]['attaining_cost']);need(table[13].value(witness)-table[12].value(witness)==maximum,'width_attaining_cost')
        total_segments+=sum(len(c.rows) for c in table.values())
    need(set(curves)==set(reachable),'all_reachable_curves')
    need(max(all_widths.values())==q(result['closure_uniform_regret_upper']),'closure_regret_width')
    need(all_widths[6]==q(result['target_uniform_regret_upper']),'target_regret_width')
    need(total_segments==result['retained_final_segments'],'final_segment_count')
    network=json.loads(read(result['rational_network']['path'],result['rational_network'],new=True))
    need(network['cost_input_column']==62 and network['floating_point_model_qualified'] is False and network['native_owner_qualified'] is False,'enriched_exact_network_scope')
    need(network['states']==[{'native_state_index':i,'state_sha256':rows[i]['state_sha256'],'legal':rows[i]['legal']} for i in reachable],'network_state_contract')
    hidden=[];hidden_keys=set()
    for item in network['hidden_units']:
        i=item['state_index'];k=q(item['knot'])
        need(i in reachable and (i,k) not in hidden_keys,'unique_state_hinge');hidden_keys.add((i,k))
        need(item['state_input_column']==reachable.index(i),'one_hot_column')
        need(q(item['state_weight'])==2 and q(item['cost_weight'])==-1 and q(item['bias'])==k-2 and ZERO<k<=TWO,'active_and_inactive_unit_identity')
        hidden.append((i,k))
    need(len(network['outputs'])==14,'output_channel_count')
    channels={};sparse_count=0;negative_count=0
    for channel,item in enumerate(network['outputs']):
        need(item['channel']==channel and q(item['bias'])==-1,'output_bias_channel')
        previous=-1;terms={i:[] for i in reachable}
        for hid,text in item['weights']:
            need(type(hid)is int and previous<hid<len(hidden),'unique_sorted_output_indices');previous=hid
            weight=q(text);need(weight!=0,'nonzero_output_weight')
            i,k=hidden[hid];need(channel in curves[i],'no_illegal_state_output_weight')
            terms[i].append((k,weight));sparse_count+=1;negative_count+=int(weight<0)
        channels[channel]=terms
    for i in reachable:
        for channel,curve in curves[i].items():
            terms=channels[channel][i];points=sorted(set(curve.knots)|{k for k,w in terms})
            for left,right in zip(points,points[1:]):
                cell();mid=(left+right)/2;active=[(k,w) for k,w in terms if k>mid]
                generated=(-ONE+sum(w*k for k,w in active),-sum(w for k,w in active))
                need(generated==curve.line(mid),'whole_interval_network_coefficients')
    counts=network['counts'];need(counts==result['network_counts'],'network_count_binding')
    need(counts['hidden_units']==len(hidden) and counts['output_nonzero_weights']==sparse_count and counts['signed_negative_output_weights']==negative_count,'network_actual_counts')
    need(counts['state_inputs']==62 and counts['scalar_cost_inputs']==1 and counts['hidden_nonzero_input_weights']==2*len(hidden) and counts['hidden_bias_words']==len(hidden) and counts['output_bias_words']==14,'network_input_bias_counts')
    need(counts['dense_parameter_count_if_materialized']==len(hidden)*64+14*(len(hidden)+1),'dense_parameter_count')
    need(counts['whole_interval_relu_identity_checks']==total_segments,'network_claimed_identity_intervals')
    target=json.loads(read(result['target_cost_policy']['path'],result['target_cost_policy'],new=True))
    need(target['state_sha256']==rows[6]['state_sha256'],'target_policy_state')
    policy=target['policy'];options={a:curves[6][a] for a in range(6) if rows[6]['legal'][a]}
    base_points=sorted({k for curve in options.values() for k in curve.knots});necessary=set(base_points)
    for left,right in zip(base_points,base_points[1:]):
        lines={a:c.line((left+right)/2) for a,c in options.items()}
        for a,b in combinations(lines,2):
            aa,am=lines[a];ba,bm=lines[b]
            if am!=bm:
                cross=(ba-aa)/(am-bm)
                if left<cross<right:necessary.add(cross)
    reported_points=[q(c) for c,a in policy['boundary_actions']]
    need(reported_points==sorted(necessary),'all_root_action_crossings_and_knots_retained')
    choose=lambda c:max(options,key=lambda a:(options[a].value(c),-a))
    for text,action in policy['boundary_actions']:need(action==choose(q(text)),'exact_boundary_tie_action')
    previous=ZERO
    for left,right,action in policy['open_cells']:
        left,right=q(left),q(right);need(left==previous and left<right<=TWO and action in options,'root_policy_partition');previous=right
        interior=[left]+[c for c in sorted(necessary) if left<c<right]+[right]
        for a,b in zip(interior,interior[1:]):
            cell();need(action==choose((a+b)/2),'whole_open_cell_action')
    need(previous==TWO and q(policy['tail_from_cost'])==TWO and policy['tail_action']==min(options),'saturated_tail_tie_policy')
    expanded=gzip.decompress(inputs['finite_certificate']);need(len(expanded)==plan['finite_certificate_expanded']['bytes'] and sha(expanded)==plan['finite_certificate_expanded']['sha256'],'finite_certificate_expansion')
    finite_rows=expanded.splitlines();need(len(finite_rows)==2172,'complete_old_finite_certificate')
    count=0
    for line in finite_rows[1:]:
        i,cost,action,lo,hi,_,_=json.loads(line)
        if i not in curves:continue
        c=F(cost,S);need(curves[i][12].value(c)==F(lo) and curves[i][13].value(c)==F(hi),'old_finite_value_parity')
        legal=[a for a in range(6) if rows[i]['legal'][a]]
        need(action==max(legal,key=lambda a:(curves[i][a].value(c),-a)),'old_finite_policy_parity');count+=1
    need(count==result['finite_certificate_parity_rows'],'complete_scoped_finite_parity_count')
    for path,pin in list(PINS.items()):
        raw=Path(path).read_bytes();need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'final_consumed_byte_identity')
    summary={'schema':'hepta.independent-cost-relu-certificate.v1','status':'PASS','checks':sum(COUNTS.values()),'check_counts':dict(COUNTS),'verified_affine_cells':CELLS,
             'source_sha256':sha(Path(__file__).read_bytes()),'producer_plan_sha256':expected_plan,'producer_result_sha256':PINS[str(source/'output/RESULT.json')]['sha256'],
             'original_graph_states':312,'successor_states':62,'network_hidden_units':len(hidden),'network_sparse_output_weights':sparse_count,'complete_finite_parity_rows':count,
             'target_uniform_regret_upper':str(all_widths[6]),'closure_uniform_regret_upper':str(max(all_widths.values())),
             'independent_method':'box-simplex vertex enumeration, exact whole-interval affine dominance and coefficient identities, independent IEEE words/digests',
             'imports_producer':False,'new_original_model_forwards':0,'new_policy_optimization':False,'new_gradients':0,'floating_point_or_native_owner_qualified':False,
             'wall_seconds':time.monotonic()-START,'inputs':PINS}
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as stream:json.dump(summary,stream,sort_keys=True,indent=2);stream.write('\n')
    signal.alarm(0)
    print(json.dumps({k:summary[k] for k in ['status','checks','verified_affine_cells','network_hidden_units','wall_seconds']},sort_keys=True))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source',required=True);parser.add_argument('--output',required=True);parser.add_argument('--plan-sha256',required=True);parser.add_argument('--checker-sha256',required=True)
    args=parser.parse_args();main(Path(args.source),Path(args.output),args.plan_sha256,args.checker_sha256)
