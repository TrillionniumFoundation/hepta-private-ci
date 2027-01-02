#!/usr/bin/env python3
"""Actual upstream scalar execution and bounded result ABI refusals. HOST only."""
import importlib.util,json,argparse,tempfile
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();root=a.root.resolve()
 spec=importlib.util.spec_from_file_location('execute_hia_budget',root/'source-r2/execute_hia_budget.py');b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
 formal=root/'formal-d5d9b688';raw=(root/'fixtures-r2/BUDGET-REQUEST.json').read_bytes();request=json.loads(raw)
 sources={name:(root/('fixtures-r2/'+name+'.hia')).read_bytes() for name in 'ABC'}
 results=[]
 def check(label,v):
  assert v,label;results.append(dict(name=label,passed=True,expected_refusal=False))
 def refuses(label,work,expected):
  try:work()
  except expected as e:results.append(dict(name=label,passed=True,expected_refusal=True,error_class=type(e).__name__,error=str(e)));return
  raise AssertionError('accepted: '+label)
 values={k:b.evaluate(s,raw,formal) for k,s in sources.items()}
 from hepta.hia_program import HIAProgramRejected
 from hepta.hia_android_arm64_scalar import AndroidArm64ScalarRejected
 check('real return values 0,1,0', [values[k][3]['values'] for k in 'ABC']==[[0],[1],[0]])
 check('selected original budget IDs 5m,10m,5m',[values[k][2]['selected_budget_id'] for k in 'ABC']==['standard_5m_20r','extended_10m_40r','standard_5m_20r'])
 check('source change with same result has same selected budget',values['A'][2]['references']['core']['sha256']!=values['C'][2]['references']['core']['sha256'] and values['A'][2]['selected_budget_id']==values['C'][2]['selected_budget_id'])
 check('all executions bind actual Core hash',all(v[3]['program_sha256']==v[2]['references']['core']['sha256'] for v in values.values()))
 check('original owner does not change with program',len({v[2]['references']['owner']['sha256'] for v in values.values()})==1)
 check('no interpreter resources or effects introduced',all(v[3]['steps']==4 and all(n==0 for n in v[3]['resources'].values()) and v[2]['effects']==[] for v in values.values()))
 def changed(**kw):d=dict(request);d.update(kw);return json.dumps(d,ensure_ascii=False).encode()
 def evaluate(source='A',data=raw):return b.evaluate(sources[source],data,formal)
 input_one=evaluate(data=changed(arguments=[1]));check('actual argument influences actual return and budget',input_one[3]['values']==[1] and input_one[2]['selected_budget_id']=='extended_10m_40r')
 refuses('unsigned argument underflow',lambda:evaluate(data=changed(arguments=[-1])),(HIAProgramRejected,))
 refuses('unsigned argument overflow',lambda:evaluate(data=changed(arguments=[2**32])),(HIAProgramRejected,))
 refuses('argument arity differs',lambda:evaluate(data=changed(arguments=[])),(HIAProgramRejected,))
 refuses('bool is not unsigned argument',lambda:evaluate(data=changed(arguments=[True])),(b.Rejected,))
 refuses('out of candidate return index',lambda:evaluate(data=changed(arguments=[2])),(b.Rejected,))
 sub=sources['B'].replace(b'int.add.wrap',b'int.sub.wrap')
 refuses('unsigned wrap result is not clamped to valid index',lambda:b.evaluate(sub,raw,formal),(b.Rejected,))
 refuses('no unauthorized budget above owner ceiling',lambda:evaluate(data=changed(budget_ceiling_id='standard_5m_20r')),(b.Rejected,))
 refuses('no duplicate candidate aliases',lambda:evaluate(data=changed(authorized_budget_ids=['standard_5m_20r']*2)),(b.Rejected,))
 refuses('foreign result ABI refused',lambda:evaluate(data=changed(result_abi='phone.perform_app_action.v1')),(b.Rejected,))
 refuses('claimed result cannot replace execution',lambda:evaluate(data=changed(scalar_result=1)),(b.Rejected,))
 refuses('effectful scalar rejected before interpretation',lambda:b.evaluate(sources['A'].replace(b'effects()',b'effects(alloc)'),raw,formal),(AndroidArm64ScalarRejected,))
 narrow=changed(budget_ceiling_id='standard_5m_20r',authorized_budget_ids=['standard_5m_20r'])
 check('one permitted candidate admits actual zero result',evaluate(data=narrow)[2]['selected_budget_id']=='standard_5m_20r')
 refuses('nonzero cannot escape singleton authorization',lambda:evaluate('B',narrow),(b.Rejected,))
 with tempfile.TemporaryDirectory(prefix='hia-budget-no-publish-') as temp:
  dest=Path(temp)/'out'
  refuses('invalid result publishes no typed candidate',lambda:b.build(sub,raw,formal,dest),(b.Rejected,))
  check('no invalid result output directory',not dest.exists())
 report={'schema':'hepta.android.hia-budget-abi-host-tests.v1','passed':True,'checks':len(results),'expected_refusals':sum(r['expected_refusal'] for r in results),'results':results,'execution_kind':'original_hepta.hia_program_runtime.execute_program','executions':{k:v[3] for k,v in values.items()},'phone_calls':0,'model_inference':False,'android_native_execution':False,'task_dispatch':False}
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:report[k] for k in ('passed','checks','expected_refusals','phone_calls')}))
if __name__=='__main__':main()
