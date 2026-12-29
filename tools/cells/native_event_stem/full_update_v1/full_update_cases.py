"""Retain raw native outcomes before any oracle or endpoint qualification."""
import hashlib,json,math,os,time,traceback
import numpy as np
from full_update_contract import *
from full_update_native_runner import NativeUpdate,encode
from full_update_reference import integer_update,expected_output
from full_float_reference import continuous_full,continuous_objective
from full_validation import compare_full

def sha(raw):return hashlib.sha256(raw).hexdigest()
def sync_directory(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def durable_write(path,raw):
    with path.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    sync_directory(path.parent)
def durable_append(path,text):
    with path.open('a') as f:
        f.write(text);f.flush();os.fsync(f.fileno())
    sync_directory(path.parent)
def write_json(path,value):durable_write(path,(json.dumps(value,indent=2,sort_keys=True)+'\n').encode())

class Qualification:
    def __init__(self,output,artifact,receipt,params,parity_root):
        self.output=output;self.params=params;self.parity_root=parity_root
        self.native_digest=receipt['artifact_sha256']
        self.native=NativeUpdate(artifact,self.native_digest)
        self.records=[];self.native_observations={};self.native_accepted={};self.qualified_accepted={}
        self.endpoints=[];self.zero_endpoints=[]
        self.integer_updates=0;self.integer_full_attempts=0;self.continuous_reverse_calls=0
        self.continuous_objective_calls=0

    def record(self,row):
        self.records.append(row)
        durable_append(self.output/'cases.jsonl',json.dumps(row,sort_keys=True)+'\n')

    def append_dispatch(self,row,started=False):
        durable_append(self.output/('dispatch_started.jsonl' if started else 'dispatch.jsonl'),json.dumps(row,sort_keys=True)+'\n')

    def dispatch(self,label,request,extent,role,rate=None):
        request_file=label+'.request.bin';output_file=label+'.output.bin'
        input_after_file=label+'.input_after.bin'
        durable_write(self.output/request_file,request)
        row={'case':label,'role':role,'call_number':self.native.calls+1,
             'request_file':request_file,'request_sha256':sha(request),'request_bytes':len(request),
             'output_file':output_file,'output_bytes':extent,'input_after_file':input_after_file,
             'input_output_allocations':'separate ctypes owned live allocations',
             'rate_q40_decimal':None if rate is None else str(rate)}
        self.append_dispatch(row,started=True)
        status,out,after,cost=self.native.call(request,extent)
        durable_write(self.output/output_file,out);durable_write(self.output/input_after_file,after)
        row.update(status=int(status),status_decimal=str(status),output_sha256=sha(out),
                   input_after_sha256=sha(after),input_unchanged=after==request,**cost)
        self.native_observations[label]=row;self.append_dispatch(row)
        return status,out,after,cost

    def retain_accepted(self,label,case,rate,parameters,request,out,role):
        """Called before assertions: a later failure never changes native selection."""
        got=self.native.decode(out,len(case['rows']))
        self.native_accepted[label]=got
        name=label+'.accepted_parameters.bin';raw=encode(got['parameters'])
        durable_write(self.output/name,raw)
        descriptor={'schema':'hepta.full-update-interval-endpoint.v1','case':label,'role':role,
            'profile':FULL_UPDATE_PROFILE,'source_commit':SOURCE_COMMIT,
            'parameter_count':PARAMETERS,'q_fraction_bits':40,'events':len(case['rows']),
            'request_file':label+'.request.bin','request_sha256':sha(request),
            'output_file':label+'.output.bin','output_sha256':sha(out),
            'parameters_before_word_offset':PARAM_START,'parameters_after_word_offset':NEW_PARAMETERS,
            'parameters_before_sha256':sha(encode(parameters)),
            'parameters_after_file':name,'parameters_after_sha256':sha(raw),
            'rate_q40_decimal':str(rate),'native_status_decimal':'0',
            'native_loss_before_q40_decimal':str(got['before']['loss']),
            'native_loss_after_q40_decimal':str(got['loss']),
            'native_artifact_sha256':self.native_digest,
            'comparison_initial_state':'exact original request boundary on both sides; never fresh_restart_state',
            'independent_interval_status':'pending' if rate>0 else 'zero_identity_check'}
        file=label+'.interval_request.json';write_json(self.output/file,descriptor)
        item={'case':label,'role':role,'file':file,'bytes':(self.output/file).stat().st_size,
              'sha256':sha((self.output/file).read_bytes()),'rate_q40_decimal':str(rate)}
        (self.endpoints if rate>0 else self.zero_endpoints).append(item)
        return got

    def valid(self,label,case,rate,parameters=None,expected_status=None,parity_name=None,role='grid'):
        params=self.params if parameters is None else parameters
        request=self.native.request(params,case,rate)
        wall=time.perf_counter_ns();cpu=time.process_time_ns();cost={};status=None;reference=None
        try:
            status,out,after,cost=self.dispatch(label,request,FULL_UPDATE_OUTPUT_WORDS*8,role,rate)
            got=self.retain_accepted(label,case,rate,params,request,out,role) if status==0 else None
            if after!=request:raise AssertionError('read-only input changed')
            timer=time.perf_counter_ns();self.integer_updates+=1
            reference=integer_update(params,case,rate)
            self.integer_full_attempts+=reference['full_evaluation_attempts']
            integer_ns=time.perf_counter_ns()-timer
            if reference.get('parameters') is not None:
                durable_write(self.output/(label+'.reference_candidate.bin'),encode(reference['parameters']))
            if status!=reference['status']:
                raise AssertionError(f'native/reference status differs: {status} versus {reference["status"]}')
            if expected_status is not None and status!=expected_status:
                raise AssertionError(f'frozen witness prediction differs: actual {status}, expected {expected_status}')
            common={'case':label,'role':role,'ok':True,'status':status,'status_decimal':str(status),
                'rate_q40_decimal':str(rate),'expected_status':expected_status,
                'request_sha256':sha(request),'output_sha256':sha(out),'input_unchanged':True,
                'integer_update_wall_ns':integer_ns,'reference_full_evaluation_attempts':reference['full_evaluation_attempts'],
                'reference_status':reference['status'],'reference_candidate_domain':reference.get('candidate_domain'),
                'reference_failure':reference.get('failure'),**cost}
            if status!=0:
                if out!=b'\xa5'*len(out):raise AssertionError('refusal changed output')
                self.record(dict(common,output_unchanged=True,native_candidate_observed=False,
                    reference_candidate_only=reference.get('parameters') is not None,
                    reference_block_changed=reference.get('block_changed'),
                    harness_wall_ns=time.perf_counter_ns()-wall,harness_cpu_ns=time.process_time_ns()-cpu))
                return None
            expected=expected_output(reference,len(case['rows']))
            for i,(a,b) in enumerate(zip(got['words'],expected)):
                if a!=b:raise AssertionError(f'complete output mismatch at {i}: {a} versus {b}')
            frozen_checks=0
            for spec in frozen_blocks().values():
                for i in range(spec['start'],spec['start']+spec['words']):
                    if params[i]!=got['parameters'][i] or params[i]!=0:raise AssertionError('frozen coordinate changed')
                    frozen_checks+=1
            parity=0
            if parity_name is not None:
                old=(self.parity_root/(parity_name+'.output.bin')).read_bytes()
                if len(old)!=FULL_OUTPUT_WORDS*8 or old!=out[:FULL_OUTPUT_WORDS*8]:
                    raise AssertionError('retained full-credit before prefix differs')
                parity=FULL_OUTPUT_WORDS
            real_params=np.asarray(params,dtype=np.float64)/Q
            timer=time.perf_counter_ns();self.continuous_reverse_calls+=1
            real=continuous_full(real_params,case['rows'],case['state'],case['targets'],'all')
            continuous_ns=time.perf_counter_ns()-timer
            if any(not np.all(np.isfinite(real[k])) for k in ('gradient','initial_adjoint','input_adjoint','loss')):
                raise AssertionError('nonfinite continuous reference')
            arrays=self.output/(label+'.continuous_before.npz')
            with arrays.open('xb') as f:
                np.savez_compressed(f,gradient=real['gradient'],initial_adjoint=real['initial_adjoint'],
                    input_adjoint=real['input_adjoint'],loss=np.asarray(real['loss']))
                f.flush();os.fsync(f.fileno())
            sync_directory(arrays.parent)
            facts=compare_full(got['before'],reference['before'],real,len(case['rows']),'all',False)
            self.continuous_objective_calls+=1
            after_loss=continuous_objective(np.asarray(got['parameters'],dtype=np.float64)/Q,
                case['rows'],case['state'],case['targets'])
            if not math.isfinite(after_loss):raise AssertionError('nonfinite candidate continuous objective')
            if rate==0 and (params!=got['parameters'] or got['loss']!=got['before']['loss'] or got['changed']!=0):
                raise AssertionError('zero rate identity failed')
            self.qualified_accepted[label]=got
            self.record(dict(common,bitexact_scalar_checks=FULL_UPDATE_OUTPUT_WORDS,
                full_credit_parity_scalar_checks=parity,frozen_coordinate_checks=frozen_checks,
                actual_changed_coordinates=got['changed'],block_changed=reference['block_changed'],
                before_credit_checks=facts,continuous_before_arrays_sha256=sha(arrays.read_bytes()),
                continuous_reverse_wall_ns=continuous_ns,continuous_objective_after=float(after_loss),
                continuous_objective_after_semantics='binary64 diagnostic only; independent outward interval pending',
                native_loss_before_q40_decimal=str(got['before']['loss']),native_loss_after_q40_decimal=str(got['loss']),
                native_decrease_q40_decimal=str(got['before']['loss']-got['loss']),
                same_objective_boundary=True,fresh_restart_state_is_separate=True,
                harness_wall_ns=time.perf_counter_ns()-wall,harness_cpu_ns=time.process_time_ns()-cpu))
            return got
        except OSError:raise
        except BaseException:
            self.record({'case':label,'role':role,'ok':False,'status':status,
                'rate_q40_decimal':str(rate),'expected_status':expected_status,
                'native_accepted_retained':label in self.native_accepted,
                'reference_status':None if reference is None else reference['status'],
                'request_sha256':sha(request),**cost,'failure':traceback.format_exc(),
                'harness_wall_ns':time.perf_counter_ns()-wall,'harness_cpu_ns':time.process_time_ns()-cpu})
            return None

    def refused(self,label,request,extent):
        try:
            status,out,after,cost=self.dispatch(label,request,extent,'malformed')
            self.record({'case':label,'role':'malformed','ok':status==1 and out==b'\xa5'*extent and after==request,
                'status':status,'expected_status':1,'input_unchanged':after==request,
                'output_unchanged':out==b'\xa5'*extent,'request_sha256':sha(request),'output_sha256':sha(out),**cost})
        except OSError:raise
        except BaseException:self.record({'case':label,'role':'malformed','ok':False,'failure':traceback.format_exc()})

    def overlap(self,label,request,offset):
        try:
            request_file=label+'.request.bin';durable_write(self.output/request_file,request)
            row={'case':label,'role':'abi_overlap','call_number':self.native.calls+1,
                'request_file':request_file,'request_sha256':sha(request),'request_bytes':len(request),
                'output_bytes':FULL_UPDATE_OUTPUT_WORDS*8,'output_offset_bytes':offset,
                'input_output_allocations':'one owned live allocation, intentionally overlapping ranges'}
            self.append_dispatch(row,started=True)
            status,before,after,cost=self.native.overlap(request,offset)
            for suffix,data in [('allocation_before.bin',before),('allocation_after.bin',after)]:
                durable_write(self.output/(label+'.'+suffix),data)
            out=after[offset:offset+FULL_UPDATE_OUTPUT_WORDS*8]
            durable_write(self.output/(label+'.output.bin'),out)
            row.update(status=int(status),status_decimal=str(status),output_file=label+'.output.bin',
                output_sha256=sha(out),allocation_before_file=label+'.allocation_before.bin',
                allocation_after_file=label+'.allocation_after.bin',allocation_bytes=len(before),
                allocation_before_sha256=sha(before),allocation_after_sha256=sha(after),**cost)
            self.native_observations[label]=row;self.append_dispatch(row)
            self.record({'case':label,'role':'abi_overlap','ok':status==4<<32 and before==after,
                'status':status,'status_decimal':str(status),'expected_status_decimal':str(4<<32),
                'whole_allocation_unchanged':before==after,'output_offset_bytes':offset,**cost})
        except OSError:raise
        except BaseException:self.record({'case':label,'role':'abi_overlap','ok':False,'failure':traceback.format_exc()})
