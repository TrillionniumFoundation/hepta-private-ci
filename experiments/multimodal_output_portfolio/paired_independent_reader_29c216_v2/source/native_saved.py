"""All saved native wire/callback joins. Never starts or evaluates native code."""
import hashlib
import json
from collections import Counter
from reader_io import require, exact, pin
from saved_tools import fword, unword, same, words

PRIMAL=('mean_increment','mean_utility','covariance','cross_moment','z',
        'normalized_weight_minus','normalized_weight_plus','maximum_weight',
        'scaled_total_weight','normalization_residual','condition_estimate',
        'increment_eigenvalue_lower_estimate','maximum_relative_residual')
REVERSE=('weight_minus','increment_minus','utility_minus','weight_plus',
         'increment_plus','utility_plus','duration_seconds','maximum_relative_linear_residual')
SCHEMA='ndu.native-c0.numeric.v1'
COMMIT='b066437990dae3b4950ac2711bcf3f7ac8f54d08'

def digest(x):
    require(type(x) is str and len(x)==64 and x!='0'*64 and all(c in '0123456789abcdef' for c in x),
            'saved nonzero complete digest')
    return x

class NativeSaved:
    def __init__(self,arm,observe):
        self.arm=arm;self.observe=observe;self.operations=Counter();self.commands=Counter()
        self.returns=Counter();self.primal={};self.scalar_steps={};self.vjps=[]
        self.wire=[];self.pending=None;self.scalar=None;self.reverse=None
        self.binding=None;self.profile=None;self.terminal=None;self.sequence=0;self.stdout=0
        self.last_primal=None;self.last_reverse=None;self.started=False

    def accept(self,entry,value):
        self.observe({'kind':'complete_native_callback','entry':entry,'original':words(value)})
        require(self.arm=='joint' and type(value) is dict,'only actual joint native session')
        op=value.get('operation');phase=value.get('phase');self.operations[op]+=1
        require(self.terminal is None,'no native callback after terminal')
        if op=='native_worker_start':
            require(phase in ('request','returned'),'native start phase')
            binding=value['binding']
            require(set(binding)=={'profile','base_native_commit','binary_path','binary_sha256','build_source_manifest_sha256'}
                    and binding['profile']==SCHEMA and binding['base_native_commit']==COMMIT,
                    'actual scalar executable ABI binding')
            digest(binding['binary_sha256']);digest(binding['build_source_manifest_sha256'])
            if phase=='request':
                require(self.binding is None and value['argv']==(binding['binary_path'],)
                        and value['cpu_seconds']==(20,25) and value['address_space_bytes']==128<<20
                        and value['command_seconds']==5.0 and value['total_io_seconds']==60.0
                        and value['max_commands']==4096 and value['max_contexts']==1024,'original process limits')
                self.binding=binding
            else:
                require(same(binding,self.binding) and type(value['pid']) is int and value['pid']>0
                        and not self.started,'original process returned once')
                self.started=True
        elif op=='native_numeric':self._wire(value)
        elif op=='native_c0_scalar':self._scalar(value)
        elif op=='native_c0_reverse':self._reverse(value)
        elif op=='native_worker_terminal':
            require(phase=='returned' and self.pending is None and self.scalar is None and self.reverse is None,
                    'complete pending numerical returns before terminal')
            require(value['exit_code']==0 and value['terminated_on_failure'] is False and value['failed'] is False
                    and value['stdout_tail_hex']=='' and value['stderr_hex']=='' and value['commands']==42
                    and value['contexts']==32 and value['stdout_bytes']==self.stdout
                    and same(value['binding'],self.binding),'exact complete native terminal')
            self.terminal=value
        elif op=='native_stderr':
            require(phase=='returned' and value['raw_hex']=='','successful original native stderr empty')
        else:raise ValueError('Unexpected native failure or unknown callback '+repr(op))

    def _wire(self,v):
        require(self.started,'native worker started before wire')
        command=v['command'];phase=v['phase'];sequence=v['sequence']
        require(command in ('HELLO','LINEARIZE','VJP','QUIT') and type(sequence) is int,'native command schema')
        raw=bytes.fromhex(v['raw_hex'])
        require(raw.endswith(b'\n') and b'\r' not in raw and raw.count(b'\n')==1 and len(raw)<=2048,
                'one complete bounded native LF message')
        row=raw[:-1].decode('ascii').split('\t')
        if phase=='request':
            require(self.pending is None and sequence==self.sequence+1 and row[:2]==[command,str(sequence)],
                    '42 actual ordered paired wire calls')
            require(hashlib.sha256(raw[:-1]).hexdigest()==v['request_sha256'],'request SHA excludes LF')
            if command=='HELLO':require(sequence==1 and row==['HELLO','1',SCHEMA],'one first HELLO')
            elif command=='LINEARIZE':
                require(self.scalar is not None and len(row)==9 and row[2]==self.scalar['conditioning_digest'],
                        'LINEARIZE exact scalar request conditioning')
                for x in row[3:]:unword(x)
                c=self.scalar['conditioning'];wanted=tuple(c['raw_weight_words'])+tuple(c['increment_words'])+tuple(c['child_words'])
                require(tuple(row[3:])==wanted,'all six original native input words')
            elif command=='VJP':
                require(self.reverse is not None and len(row)==6,'VJP belongs to actual reverse request')
                primal=dict(self.reverse['step']['native_primal']);handle=primal['handle']
                require(handle in self.primal and same(primal,self.primal[handle])
                        and row[2:]==[str(handle),primal['request_digest'],fword(self.reverse['mean_utility_seed']),
                                     fword(self.reverse['z_seed'])],'VJP exact retained primal and two seeds')
            else:require(sequence==42 and len(row)==2,'one final QUIT')
            self.sequence=sequence;self.commands[command]+=1;self.pending=(v,raw,row)
        else:
            require(phase=='returned' and self.pending is not None,'returned wire must follow original request')
            request,request_raw,args=self.pending
            require(sequence==request['sequence'] and command==request['command']
                    and pin(raw)['sha256']==v['return_sha256'],'return full raw identity includes LF')
            require(row[:4]==['OK',str(sequence),command,request['request_sha256']] and row[-1]=='DENY_ALL',
                    'original success header and authority DENY_ALL')
            io=v['io_prefix'];require(io['sequence']==sequence and io['stdin_written_bytes']==len(request_raw)
                    and io['stdout_pending_hex']=='' and io['stderr_bytes']==0,'complete untruncated native wire IO')
            if command=='HELLO':
                require(len(row)==10 and row[4]==SCHEMA and row[6:9]==['1000000','1024','4096'],'original HELLO fields')
                self.profile=digest(row[5])
            elif command=='LINEARIZE':
                require(len(row)==22 and row[4]==str(sequence),'13 primal words and exact handle')
                p=dict(zip(PRIMAL,(unword(x) for x in row[8:-1])))
                p.update(handle=sequence,request_digest=row[3],law_digest=digest(row[5]),estimate_digest=digest(row[6]),
                    receipt_digest=digest(row[7]),conditioning_digest=args[2],input_words=tuple(args[3:]),
                    authority='DENY_ALL',duration_micros=1000000,convention='Increment')
                require(p['covariance']>0 and p['normalized_weight_minus']>0 and p['normalized_weight_plus']>0,
                        'saved strictly positive original covariance and normalized law')
                self.primal[sequence]=p;self.last_primal=p
            elif command=='VJP':
                p=self.primal[int(args[2])]
                require(len(row)==17 and row[4]==args[2] and row[5:7]==[p['law_digest'],p['estimate_digest']],
                        '8 complete cotangent words bound to original primal')
                q=dict(zip(REVERSE,(unword(x) for x in row[8:-1])))
                q.update(seed_digest=digest(row[7]),law_digest=row[5],estimate_digest=row[6],authority='DENY_ALL')
                self.last_reverse=q;self.vjps.append({'handle':p['handle'],'request':request,'returned':v,'decoded':q})
            else:require(len(row)==6 and row[4]=='32','QUIT binds all32 original factors')
            self.wire.append({'request':request,'returned':v});self.stdout+=len(raw)
            self.returns[command]+=1;self.pending=None

    def _scalar(self,v):
        if v['phase']=='request':
            require(self.scalar is None and self.pending is None,'one live scalar request')
            c=v['conditioning'];raw=json.dumps(c,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
            require(hashlib.sha256(raw).hexdigest()==v['conditioning_digest'],'whole exact conditioning SHA')
            require(len(c['full_state_words'])==400 and len(c['feature_words'])==8 and c['duration_micros']==1000000
                    and c['clock_scope']=='h1_model_reference_not_QVI_or_wall','full400 state/fixed native model clock')
            for x in (*c['full_state_words'],*c['feature_words'],*c['child_words'],*c['raw_weight_words'],*c['increment_words'],c['current_fee_word']):unword(x)
            require(same(c['native_binding'],dict(self.binding,covariance_profile_digest=self.profile)),
                    'scalar complete current native binding')
            self.scalar=v;self.last_primal=None
        else:
            require(v['phase']=='returned' and self.scalar is not None and self.last_primal is not None,'complete scalar pair')
            s=v['step'];p=dict(s['native_primal']);c=self.scalar['conditioning']
            require(same(p,self.last_primal) and s['conditioning_digest']==self.scalar['conditioning_digest'],
                    'saved scalar has actual13-field native return, no replacement')
            require(same(s['mean'],p['mean_utility']) and same(s['z'],p['z'])
                    and same(s['weights'],(p['normalized_weight_minus'],p['normalized_weight_plus']))
                    and same(s['coefficients'],self.scalar['coefficients'])
                    and tuple(fword(x) for x in s['increments'])==tuple(c['increment_words']),
                    'actual scalar fields/coefficients/law join native wire')
            require(fword(v['outside_fee'])==c['current_fee_word']
                    and same(v['net_value'],s['value']-v['outside_fee'])
                    and v['old_closed_step_reused'] is False and v['covariance_forced_to_one'] is False,
                    'original fee stays outside current cubic; no covariance substitution')
            for name in ('value','mean','z','denominator','g_z','residual','monotonicity_margin'):fword(s[name])
            require(s['denominator']>0 and len(s['feature_derivatives'])==8 and len(s['coefficient_derivatives'])==3,
                    'complete scalar saved diagnostic dimensions')
            self.scalar_steps[p['handle']]=s;self.scalar=None;self.last_primal=None

    def _reverse(self,v):
        if v['phase']=='request':
            require(self.reverse is None and self.pending is None,'one saved reverse request')
            handle=dict(v['step']['native_primal'])['handle']
            require(handle in self.scalar_steps and same(v['step'],self.scalar_steps[handle])
                    and v['mean_increment_covariance_raw_cross_seeds']==0
                    and v['old_closed_child_probability_vjp_called'] is False,'exact original scalar reverse scope')
            self.reverse=v;self.last_reverse=None
        else:
            require(v['phase']=='returned' and self.reverse is not None and self.last_reverse is not None,'complete reverse pair')
            r=v['returned'];n=self.last_reverse
            require(same(r['native_return'],n) and same(r['children'],(n['utility_minus'],n['utility_plus']))
                    and same(r['current_fee'],-self.reverse['value_bar'])
                    and same(r['duration_storage_bar'],n['duration_seconds']) and n['duration_seconds']==0.0
                    and r['fixed_h1_no_physical_clock_derivative'] is True,'full8 saved native words and fixed-h fee cotangent')
            require(len(r['features'])==8 and len(r['full_state'])==400 and len(r['coefficient_bars'])==3
                    and all(fword(x)=='0000000000000000' for x in r['full_state'][8:]),
                    'actual full400 state includes psi8 once and392 zero tail')
            for x in (*r['features'],*r['full_state'],*r['coefficient_bars'],r['probability_plus']):fword(x)
            self.reverse=None;self.last_reverse=None

    def finish(self):
        want={'HELLO':1,'LINEARIZE':32,'VJP':8,'QUIT':1}
        if self.arm=='direct':
            require(not self.operations and not self.wire,'Direct has no native process or command')
            return {'commands':0,'original_callbacks':0,'new_native_calls':0}
        require(dict(self.commands)==want and dict(self.returns)==want and len(self.primal)==32
                and len(self.scalar_steps)==32 and len(self.vjps)==8 and self.terminal is not None,
                'complete42 commands/32 LIN/8 VJP original saved matrix')
        expected={'native_worker_start':2,'native_numeric':84,'native_c0_scalar':64,
                  'native_c0_reverse':16,'native_worker_terminal':1}
        require({k:v for k,v in self.operations.items() if k!='native_stderr'}==expected,
                '167 nonstderr actual native callbacks, separately from Recorder')
        return {'commands':42,'linearize':32,'vjp':8,'original_callbacks':167,
                'primal_numeric_fields':13,'vjp_numeric_fields':8,'wire_pairs':self.wire,
                'primal_words':{str(k):words(v) for k,v in self.primal.items()},
                'vjp_words':words(self.vjps),'terminal':self.terminal,'new_native_calls':0,
                'cubic_or_vjp_recomputation':False}
