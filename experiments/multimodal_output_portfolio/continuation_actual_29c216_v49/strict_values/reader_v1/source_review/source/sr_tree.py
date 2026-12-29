"""Independent finite-tree joins of saved requests/returns, not an evaluator.

Only point decoding, fee subtraction and interval edge algebra are performed.
Every transcendental and implicit-root value is taken from its original return.
"""
from fractions import Fraction
import re
import sr_contract as C
from sr_io import parse, pin
from sr_words import need, S, scalar, word_ratio, point, boxed, unbox, sub
from sr_trace import Traces


def domain(data):
    need(set(data)=={'schema','a_definition','binding','candidate_id','comparison_family_sha256',
      'context_log_f64_le','payoff_semantics','rows','support_size','terminal_mode'},'Complete literal5 input')
    need(data['schema']=='ndu.finite-n2.saved-digital-real-interval.v1'
      and data['a_definition']=='rn64_one_plus_rho' and data['terminal_mode']=='literal5'
      and type(data['support_size']) is int and data['support_size']==1
      and data['payoff_semantics']=='retained_numeric_atoms','One fixed literal5 mathematical definition')
    def sha(x):
        need(type(x) is str and re.fullmatch('[0-9a-f]{64}',x),'Exact source SHA')
    for x in (data['candidate_id'],data['comparison_family_sha256'],*data['binding'].values()):sha(x)
    def logs(words,n,lower,significant):
        need(type(words) is list and len(words)==n,'Complete fixed log-law support')
        vals=[word_ratio(x) for x in words]
        need(all(lower<=x<=0 for x in vals) and max(vals)>=significant,'Saved log-law domain')
    logs(data['context_log_f64_le'],2,-2,-1)
    need(type(data['rows']) is list and len(data['rows'])==2,'Exactly two saved rows')
    for row in data['rows']:
        need(set(row)=={'row_id','packet_id','state_sha256','policy_log_f64_le','fees','events','terminals'},
             'Complete row input fields')
        for k in ('row_id','packet_id','state_sha256'):sha(row[k])
        logs(row['policy_log_f64_le'],5,-16,-2)
        fees=row['fees'];sha(fees['source_sha256'])
        need(set(fees)=={'source_sha256','stop','terminal','current','dynamic_root','critic'}
          and type(fees['current']) is list and type(fees['terminal']) is list
          and len(fees['current'])==len(fees['terminal'])==4,'Exact fee locations and complete modes')
        for x in [fees[k] for k in ('stop','dynamic_root','critic')]+fees['current']+fees['terminal']:
            need(0<=scalar(x)<=Fraction(1,4),'Actual nonnegative bounded fee')
        need(type(row['events']) is list and len(row['events'])==4,'Four complete C0 events')
        for m,e in enumerate(row['events']):
            need(set(e)=={'mode','source_sha256','raw_weight_f64_le','increment_f64_le',
              'quality_log_f64_le','rho_f64_le','kappa_f64_le','amplitude_f64_le'}
              and type(e['mode']) is int and e['mode']==m,'Ordered original mode and complete law')
            sha(e['source_sha256'])
            need(len(e['raw_weight_f64_le'])==len(e['increment_f64_le'])==2,'Both original atoms')
            w=[word_ratio(x) for x in e['raw_weight_f64_le']]
            need(all(Fraction(1,16)<=x<=Fraction(15,16) for x in w),'Positive original raw-weight words')
            xm,xp=[word_ratio(x) for x in e['increment_f64_le']]
            need(-8<=xm<0<xp<=8 and 1<=xp-xm<=8,'Fixed nondegenerate increment domain')
            logs(e['quality_log_f64_le'],2,-16,-2)
            for key,hi in (('rho',1),('kappa',Fraction(1,4)),('amplitude',Fraction(1,4))):
                q=word_ratio(e[key+'_f64_le']);need(0<=q<=hi,'Original coefficient domain')
                if key in ('rho','kappa'):need(S%q.denominator==0,'Exact-grid original coefficient')
        need(type(row['terminals']) is list and len(row['terminals'])==9,'Nine original terminal atoms')
        for key,node in zip(C.NODE_KEYS,row['terminals']):
            need(set(node)=={'key','source_sha256','values'} and node['key']==key
                 and len(node['values'])==5,'Ordered Stop/paid five-quality atom')
            sha(node['source_sha256'])
            for x in node['values']:need(0<=scalar(x)<=1,'Actual original bounded hard atom')
    need(data['rows'][0]['row_id']!=data['rows'][1]['row_id']
         and data['rows'][0]['packet_id']!=data['rows'][1]['packet_id'],'Distinct actual ordered rows')


def event_record(e):
    return {'mode':e['mode'],'source_sha256':e['source_sha256'],
      'raw_weights':[{'f64_le':x} for x in e['raw_weight_f64_le']],
      'increments':[{'f64_le':x} for x in e['increment_f64_le']],
      'quality_logs':[{'f64_le':x} for x in e['quality_log_f64_le']],
      **{k:{'f64_le':e[k+'_f64_le']} for k in ('rho','kappa','amplitude')}}


class Records:
    def __init__(self,archive,check):
        self.a,self.check=archive,check;self.next_sequence=0;self.bytes=0
        raw=archive.member('math/ACKS.jsonl')
        need(raw.endswith(b'\n'),'Complete durable math ACK stream')
        self.acks=[parse(x,no_float=True) for x in raw.splitlines()]
        check('math.exact136_original_ACKs',len(self.acks)==136)
        for seq,row in enumerate(self.acks):
            need(set(row)=={'sequence','label','name','bytes','sha256'} and type(row['sequence']) is int
              and row['sequence']==seq and row['name']=='%04d.original'%seq
              and type(row['label']) is str,'Original contiguous math journal')
            check('math.ACK.%03d'%seq,{k:row[k] for k in ('bytes','sha256')}==archive.pins['math/'+row['name']])
        check('math.no_unlisted_records',set(n for n in archive.pins if n.startswith('math/'))==
          {'math/ACKS.jsonl'}|{'math/'+x['name'] for x in self.acks})
        self.traces=Traces(check)

    def take(self,label):
        seq=self.next_sequence;need(seq<136,'No extra mathematical record')
        ack=self.acks[seq];raw=self.a.member('math/'+ack['name'])
        self.check('math.order.%03d'%seq,ack['label']==label)
        self.next_sequence+=1;self.bytes+=len(raw)
        return parse(raw,no_float=True),raw,{'sequence':seq,'bytes':len(raw),'sha256':pin(raw)['sha256'],'durable':True}

    def literal(self,label,expected):
        value,_,_=self.take(label)
        self.check(label+'.complete_saved_value',value==expected)
        return value

    def call(self,label,expected):
        request,_,ack=self.take(label+'.request')
        self.check(label+'.actual_request_edges',request==expected)
        value,_,_=self.take(label+'.return')
        self.check(label+'.request_return_ACK',set(value)=={'request_ack','returned','complete_primitive_trace'}
          and value['request_ack']==ack)
        return self.traces.audit(label,value,request)

    def ce(self,label,logs,values):
        return self.call(label,{'saved_logs':[{'f64_le':x} for x in logs],
          'propagated_values':values,'eta':4,'raw_and_normalized_both_retained':True})


def row_chain(records,row,i):
    terminals=[]
    for node in row['terminals']:
        values=[boxed(point(x)) for x in node['values']]
        records.literal('row%d.terminal.%s.literal'%(i,node['key']),{
          'source_sha256':node['source_sha256'],'literal_values':node['values'],
          'returned':values,'inner_terminal_CE_not_recomputed':True})
        terminals.append(values)
    fees=row['fees'];jvalues=[boxed(sub(unbox(terminals[0][0]),point(fees['stop'])))]
    for m,e in enumerate(row['events']):
        gross=[terminals[1+2*m+s][0] for s in (0,1)]
        children=[boxed(sub(unbox(x),point(fees['terminal'][m]))) for x in gross]
        returned=records.call('row%d.C0.%d'%(i,m),{
          'source_sha256':e['source_sha256'],'state_sha256':row['state_sha256'],
          'event':event_record(e),'gross_terminal_values':gross,'common_terminal_fee':fees['terminal'][m],
          'children':children,'a_definition':'rn64_one_plus_rho'})
        net=sub(sub(unbox(returned),point(fees['current'][m])),point(fees['dynamic_root']))
        jvalues.append(boxed(net))
    action=records.ce('row%d.J.action'%i,row['policy_log_f64_le'],jvalues)
    result={k:boxed(sub(unbox(action[mode]),point(fees['critic'])))
            for k,mode in (('J_raw','raw'),('J_normalized','normalized'))}
    for column,name in enumerate(C.COLUMNS[2:],1):
        values=[terminals[0][column]]
        for m,e in enumerate(row['events']):
            ret=records.ce('row%d.H%d.event%d'%(i,column,m),e['quality_log_f64_le'],
              [terminals[1+2*m+s][column] for s in (0,1)])
            values.append(ret['normalized'])
        ret=records.ce('row%d.H%d.action'%(i,column),row['policy_log_f64_le'],values)
        result[name]=ret['normalized']
    records.literal('row%d.complete'%i,{'row_id':row['row_id'],'packet_id':row['packet_id'],
      'gross_terminals':terminals,'J_action_values':jvalues,'fees':fees,'values':result,
      'H_contains_cash_or_C0':False,'event_quality_logs_not_replaced_by_raw_probability_words':True})
    return result


def audit_tree(archive,check):
    records=Records(archive,check);data,input_raw,_=records.take('input.original.json')
    check('math.input_exact_generated_original',input_raw==archive.member('generated/STRICT_INPUT.original.json'))
    domain(data)
    records.call('ln2',{'precision_bits':192,'terms':128})
    rows=[row_chain(records,row,i) for i,row in enumerate(data['rows'])]
    values={}
    for name in C.COLUMNS:
        cell=records.ce('context.'+name,data['context_log_f64_le'],[row[name] for row in rows])
        values[name]=cell['raw' if name=='J_raw' else 'normalized']
    before_bytes=records.bytes
    result,raw,_=records.take('result')
    expected={'schema':data['schema']+'.result','evaluation_completed':True,
      'input_sha256':pin(input_raw)['sha256'],
      **{k:data[k] for k in ('candidate_id','comparison_family_sha256','a_definition','terminal_mode',
                            'support_size','payoff_semantics','binding','context_log_f64_le')},
      'ordered_packet_ids':[r['packet_id'] for r in data['rows']], 'terminal_supports':None,
      'values':values,'counts':C.COUNTS,'arithmetic_operations':result['arithmetic_operations'],
      'records_before_this_result':135,'bytes_before_this_result':before_bytes,
      'origin_admission':'separate caller responsibility; hashes are not independent proof',
      'neural_or_codec_IEEE_error_bound':False,'real_generator_gradient_claimed':False,
      'historical_F64_acceptance_changed':False,'actual_adoption_authorized':False}
    check('six_final_intervals_are_original_context_returns',result==expected
          and raw==archive.member('generated/STRICT_RESULT.original.json')
          and type(result['arithmetic_operations']) is int and result['arithmetic_operations']==288027
          and records.next_sequence==136)
    summary=records.traces.finish()
    summary.update(math_records=136,math_original_bytes=records.bytes,
      terminal_literals=18,C0_returns=8,CE_returns=48,context_returns=6,
      recorded_original_arithmetic_operations=result['arithmetic_operations'],
      all_final_saved_intervals=values,fee_location_relations_checked=True,
      raw_J_and_normalized_H_kept_separate=True,new_math_evaluations=0)
    return data,result,summary
