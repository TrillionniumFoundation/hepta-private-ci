"""Durable replay of the Gemma action protocol using its worker/evaluator helpers.

No model calls occur in this module. Uncertain in-flight actions fail closed.
"""
import json
import shutil
import time
import uuid
from pathlib import Path
import torch
import harness as h
from .isolation import ROOT
from .manifest import sha
from .numerical import Worker, Vault, evaluator_for, workspace

TERMINAL = {'valid_repair','valid_not_improved','abstained','invalid_submission',
            'protocol_violation','budget_exhausted','execution_failure','budget_interruption'}
FIELDS={'diagnose':{'tool','text'},'python':{'tool','code'},'evaluate':{'tool','candidate_id'},
        'submit':{'tool','candidate_id','diagnosis'}}


def validate_action(raw):
    action=h.parse_action(raw) if isinstance(raw,str) else dict(raw)
    action={k:v for k,v in action.items() if v is not None}
    if action.get('tool') not in FIELDS or set(action)!=FIELDS[action['tool']]:
        raise ValueError('Expected exactly one action with the protocol fields')
    if any(not isinstance(v,str) for v in action.values()):
        raise ValueError('Action fields must be strings')
    return action


class Controller:
    def __init__(self, case, directory):
        self.case,self.directory=case,Path(directory).resolve()
        self.directory.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.path=self.directory/'record.json'
        self.settings=case['settings']
        if sha(ROOT/case['source'])!=case['source_sha256'] or sha(ROOT/case['network'])!=case['network_sha256']:
            raise ValueError('Frozen model or architecture changed')
        self.evaluator=evaluator_for(case)
        self.original=self.evaluator.load_state(ROOT/case['source'])
        initial=self.evaluator.metrics(self.original,'validation')
        if initial!=case['gemma_initial_validation']:
            raise ValueError('Initial metrics differ from corresponding Gemma run')
        if self.path.exists():
            self.record=json.loads(self.path.read_text())
            if self.record['case_id']!=case['id'] or self.record['settings']!=self.settings:
                raise ValueError('Resume configuration mismatch')
        else:
            self.record={'schema':'mnist-weight-repair-run-v1','run_id':uuid.uuid4().hex,'case_id':case['id'],
                         'fault':case['fault'],'condition':case['condition'],
                         'experiment':{'architecture':case['architecture'],'family':case['family'],'backend':'codex'},
                         'settings':self.settings,'source_sha256':case['source_sha256'],
                         'manifest_sha256':sha(ROOT/case['split_manifest']),
                         'started_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
                         'messages':case['initial_messages'].copy(),'initial_validation':initial,
                         'actions':{},'events':[],'candidate_history':[],'evaluated':{},
                         'diagnosis_before_edit':None,'final_diagnosis':None,'status':'running',
                         'budgets_consumed':{'tool_calls':0,'validation_evaluations':0 if self.settings['hide_validation_feedback'] else 1,
                                             'max_tool_calls':self.settings['max_tool_calls'],
                                             'max_validation_evaluations':self.settings['max_validation_evaluations']}}
            self.save()
        self.worker=None
        if any(a['phase']=='pending' for a in self.record['actions'].values()):
            raise RuntimeError('Uncertain interrupted action; refusing to replay or spend additional allowance')
        if self.record['status'] in TERMINAL:
            return
        oldwork=self.directory/'worker'
        if oldwork.exists():shutil.rmtree(oldwork)
        self.work=workspace(self.directory,case)
        self.worker=Worker(self.work,self.settings['seed'])
        self.record['worker_ready']=self.worker.ready
        self.vault=Vault(self.directory,self.work,self.evaluator,self.original,case['no_bias'])
        # Rebuild a lost persistent Python scope only from committed actions. Never retry a pending mutation.
        for item in self.record['actions'].values():
            if item['action']['tool']=='python':
                result=self.worker.python(item['action']['code'],self.settings['python_timeout_seconds'])
                if result!=item['result']:
                    self.close();raise RuntimeError('Worker replay diverged; manual reconciliation required')
        for ident in self.vault.index:
            self.vault.accept(ident)
        self.save()

    def save(self):
        h.write_json(self.path,self.record)

    def finish(self,status,reason,state=None):
        self.record['status'],self.record['termination_reason']=status,reason
        self.record['finished_at_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
        if state is None:
            state=self.original
            self.record['fallback']='original faulty checkpoint'
        self.record['final_test']=self.evaluator.metrics(state,'test')
        self.save()

    def process(self,action_id,action):
        action=validate_action(action)
        previous=self.record['actions'].get(action_id)
        if previous:
            if previous['action']!=action:raise ValueError('Action ID reused with different payload')
            if previous['phase']!='complete':raise RuntimeError('Uncertain action; cannot retry')
            return previous['result']
        if self.record['status']!='running':raise RuntimeError('Experiment already stopped')
        budgets=self.record['budgets_consumed']
        if budgets['tool_calls']>=self.settings['max_tool_calls']:
            self.finish('budget_exhausted','Tool call limit reached');return {'ok':False,'error':'Tool call limit reached'}
        budgets['tool_calls']+=1
        self.record['actions'][action_id]={'phase':'pending','action':action,'started_at':time.time()}
        self.save()
        tool=action['tool'];hidden=self.settings['hide_validation_feedback']
        result={'ok':True}
        try:
            if self.record['diagnosis_before_edit'] is None and tool!='diagnose' and not (hidden and tool in ('python','submit')):
                self.finish('protocol_violation','Diagnosis required before submission')
                result={'ok':False,'error':'Diagnosis required before submission'}
            elif tool=='diagnose':
                if not action['text'].strip():
                    self.finish('protocol_violation','Empty initial diagnosis')
                    result={'ok':False,'error':'Empty diagnosis'}
                else:
                    if self.record['diagnosis_before_edit'] is None:self.record['diagnosis_before_edit']=action['text'].strip()
                    result={'ok':True,'diagnosis_recorded':True}
            elif tool=='python':
                if len(action['code'])>12000:
                    result={'ok':False,'error':'code must be a string of at most 12000 chars'}
                else:
                    result=self.worker.python(action['code'],self.settings['python_timeout_seconds'])
                    # Reuse the worker's gradient guard; arbitrary handwritten optimization is audited, not proven absent.
                    self.record['events'].append({'kind':'python_result','code':action['code'],'result':result})
                    for path in sorted((self.work/'candidates').glob('*.pt')):
                        try:self.vault.accept(path.stem)
                        except Exception as error:
                            self.record['events'].append({'kind':'candidate_rejected','candidate_id':path.stem,'error':str(error)})
                    if result.get('protocol_violation'):self.finish('protocol_violation',result['protocol_violation'])
            elif tool=='evaluate':
                if hidden:result={'ok':False,'error':'Validation evaluation is unavailable in this experiment'}
                elif budgets['validation_evaluations']>=self.settings['max_validation_evaluations']:
                    result={'ok':False,'error':'Validation evaluation budget exhausted'}
                else:
                    budgets['validation_evaluations']+=1
                    self.save()  # Failed evaluations count just as in the original controller.
                    try:
                        state,info=self.vault.accept(action['candidate_id'])
                        metrics=self.evaluator.metrics(state,'validation')
                        self.record['evaluated'][action['candidate_id']]=info['sha256']
                        result={'ok':True,'candidate_id':action['candidate_id'],**h.feedback(metrics,self.record['initial_validation'],self.settings['retention_tolerance'])}
                        self.record['candidate_history'].append({'candidate_id':action['candidate_id'],**info,'validation':result})
                    except Exception as error:result={'ok':False,'error':type(error).__name__+': '+str(error)}
                    self.record['events'].append({'kind':'validation_result','result':result})
            elif tool=='submit':
                self.record['final_diagnosis']=action['diagnosis']
                try:
                    if not action['diagnosis'].strip():raise ValueError('A final diagnosis is required')
                    ident=action['candidate_id']
                    abstained=self.settings['allow_abstain_submission'] and ident in ('model','original')
                    if not hidden and ident not in self.record['evaluated'] and not abstained:
                        raise ValueError('Candidate must be evaluated before submission')
                    if abstained:state,info=self.original,{'sha256':self.case['source_sha256'],'parameter_diff':{}}
                    else:
                        state,info=self.vault.accept(ident)
                        if not hidden and self.record['evaluated'][ident]!=info['sha256']:
                            raise ValueError('Candidate changed after validation')
                    if hidden:self.record['candidate_history'].append({'candidate_id':ident,**info})
                    abstained=bool(abstained or (self.settings['allow_abstain_submission'] and not info['parameter_diff']))
                    self.record.update(final_candidate_id=ident,abstained=abstained)
                    final=h.feedback(self.evaluator.metrics(state,'validation'),self.record['initial_validation'],self.settings['retention_tolerance'])
                    self.record['final_validation']=final
                    improved=final['balanced_accuracy_gain']>0
                    status='abstained' if abstained else ('valid_repair' if improved and final['retention_pass'] else 'valid_not_improved')
                    self.record['outcome_detail']=('abstained' if abstained else 'retention_failure' if not final['retention_pass'] else 'successful_repair' if improved else 'not_improved')
                    self.finish(status,'Submitted unchanged source' if abstained else 'Submitted valid candidate',state)
                except Exception as error:
                    self.finish('invalid_submission',type(error).__name__+': '+str(error))
                    result={'ok':False,'error':str(error)}
        except Exception as error:
            # Leave the action pending: its effect may be uncertain and must not be retried.
            self.finish('execution_failure','Uncertain action: '+repr(error))
            raise
        self.record['actions'][action_id].update(phase='complete',result=result,completed_at=time.time())
        self.record['events'].append({'kind':'action','action_id':action_id,'action':action})
        self.record['messages'].append({'role':'assistant','content':json.dumps(action)})
        if self.record['status']=='running':
            self.record['messages'].append({'role':'user','content':'TOOL_RESULT '+h.tool_message(result,self.settings['max_tool_output_chars'])})
            if budgets['tool_calls']>=self.settings['max_tool_calls']:
                self.finish('budget_exhausted','Tool call limit reached without submission')
        self.save()
        return result

    def close(self):
        if self.worker is not None:
            self.worker.close();self.worker=None
