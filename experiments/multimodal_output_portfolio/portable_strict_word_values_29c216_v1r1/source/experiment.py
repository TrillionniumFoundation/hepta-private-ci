"""One predeclared finite interval matrix. Called only by an authorized runner."""
import profile as P
from dyadic import Math, Trace
from saved_input import load_inputs
from words import canonical_json
import values

def run(package,binding,store):
    inputs,input_ref=store.call('saved.fixed_input_admission',
        {'input_names':tuple(binding['input_paths']),'selection':P.declaration(),
         'requires_full_original_stream_scan':True},
        lambda:load_inputs(package,binding,store),cap=3*1024**2)
    math=Math()
    trace=Trace()
    _,lnref=store.call('strict.ln2',{'terms':P.LOG_TERMS,'bits':P.Q},
        lambda:{'ln2':math.initialize_ln2(trace).saved()},cap=P.SMALL_CAP,trace=trace)
    c=values.coefficients(math,inputs['coefficient_definition'])
    tables={};table_refs={}
    for name in inputs['row_order']:
        row=inputs['rows'][name];trace=Trace()
        table,ref=store.call('strict.fixed_hard_terminal_table',
            {'row_id':name,'input_original':input_ref,'ln2_original':lnref},
            lambda row=row:values.terminal_table(math,row,trace,c),cap=P.TERMINAL_CAP,trace=trace)
        tables[name]=table;table_refs[name]=ref
    row_results={};row_refs={};contexts={}
    for phase in P.PHASES:
        row_results[phase]=[];row_refs[phase]=[]
        for name in inputs['row_order']:
            trace=Trace();row=inputs['rows'][name];owner=inputs['owners'][phase]
            result,ref=store.call('strict.fixed_owner_row',
                {'phase':phase,'row_id':name,'owner_record_id':owner['record_id'],
                 'input_original':input_ref,'terminal_table_original':table_refs[name]},
                lambda row=row,owner=owner,name=name:values.evaluate_row(math,row,owner,tables[name],trace,c),
                cap=P.ROW_CAP,trace=trace)
            # The complete value and primitive returns are already durable.
            if len(result['node_returns'])!=21 or len(result['termination_paths'])!=21:
                raise AssertionError('Complete fixed row output count')
            row_results[phase].append({'row_id':name,'J':result['J'],'H':result['H']})
            row_refs[phase].append(ref)
            del result,trace
        contexts[phase]={}
        for kind in ('J','H'):
            trace=Trace()
            point=inputs['machine_context_words'][phase][kind]['word']
            result,ref=store.call('strict.context',
                {'phase':phase,'kind':kind,'row_originals':tuple(row_refs[phase]),
                 'original_machine_context_record':inputs['machine_context_words'][phase][kind]['record_id']},
                lambda kind=kind,phase=phase,point=point:values.context(
                    math,kind,phase,[r[kind] for r in row_results[phase]],point,trace,c),
                cap=P.CONTEXT_CAP,trace=trace)
            contexts[phase][kind]=result
    comparison,comparison_ref=store.call('strict.fixed_owner_comparison',
        {'owners':inputs['owners'],'definition':'strict value endpoints only; no Armijo/gradient claim'},
        lambda:values.compare(math,contexts),cap=P.SMALL_CAP)
    complete={'schema':P.SCHEMA,'evaluation_completed':True,'source_only_at_authorship':True,
              'new_interval_numerical_evaluation':True,'declaration':P.declaration(),
              'input_original':input_ref,'comparison_original':comparison_ref,
              'coefficient_definition':inputs['coefficient_definition'],
              'contexts':contexts,'comparison':comparison,'row_order':inputs['row_order'],
              'row_endpoints':row_results,'complete_row_originals':row_refs,
              'arithmetic_operations':math.ops,'counts':math.counts,
              'automatic_adoption':False,'new_model_or_gradient_or_FD_calls':0,
              'claim_scope':'two saved raw-aware owners on fixed original 48 training contexts; not generalization'}
    # Preserve the complete matrix before count assertions or acceptance decisions.
    store.file('MATRIX_RETURN.original.json',store.encode(complete))
    if math.counts!=P.EXPECTED:
        raise AssertionError('Fixed interval matrix counts differ')
    store.file('RESULT.json',store.encode(complete))
    return complete
