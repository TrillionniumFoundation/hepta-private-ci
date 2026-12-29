"""Retain every native request/output and complete-reference qualification result."""
import hashlib,json,time,traceback
from pathlib import Path
import numpy as np
from full_contract import *
from full_native_runner import NativeFull,full_request,decode_full,encode
from full_integer_reference import integer_full
from full_float_reference import continuous_full
from full_validation import compare_full


def sha(raw):return hashlib.sha256(raw).hexdigest()


class Qualification:
    def __init__(self,output,artifact,build,params,scope):
        self.output=output;self.params=params;self.real_params=np.asarray(params,dtype=np.float64)/Q
        self.scope=scope;self.native=NativeFull(artifact,build['artifact_sha256'],scope)
        self.records=[];self.observations={};self.original_raw={}
        self.integer_evaluations=0;self.continuous_evaluations=0;self.subset_evaluations=0

    def record(self,row):
        self.records.append(row)
        with (self.output/'cases.jsonl').open('a') as f:f.write(json.dumps(row,sort_keys=True)+'\n')

    def dispatch(self,label,request,output_bytes=FULL_OUTPUT_WORDS*8):
        (self.output/(label+'.request.bin')).write_bytes(request)
        with (self.output/'dispatch.jsonl').open('a') as f:
            f.write(json.dumps({'case':label,'call_number':self.native.calls+1,'request_sha256':sha(request),
                                'request_bytes':len(request),'output_bytes':output_bytes,
                                'input_output_allocations':'separate ctypes owned allocations'})+'\n')
        status,out,costs=self.native.call_raw(request,output_bytes)
        (self.output/(label+'.output.bin')).write_bytes(out)
        return status,out,costs

    def valid(self,label,case,parameters=None,ordinary=False):
        params=self.params if parameters is None else parameters
        real_params=np.asarray(params,dtype=np.float64)/Q
        request=full_request(params,case['rows'],case['state'],case['targets'])
        started=time.perf_counter_ns();cpu=time.process_time_ns();costs={}
        try:
            status,out,costs=self.dispatch(label,request)
            if status!=0:raise AssertionError(f'native refused declared valid case: {status}')
            got=decode_full(out,len(case['rows']))
            timer=time.perf_counter_ns();integer=integer_full(params,case['rows'],case['state'],case['targets'],self.scope)
            self.integer_evaluations+=1;integer_ns=time.perf_counter_ns()-timer
            timer=time.perf_counter_ns();real=continuous_full(real_params,case['rows'],case['state'],case['targets'],self.scope)
            self.continuous_evaluations+=1;continuous_ns=time.perf_counter_ns()-timer
            arrays=self.output/(label+'.continuous.npz')
            np.savez_compressed(arrays,gradient=real['gradient'],initial_adjoint=real['initial_adjoint'],
                                input_adjoint=real['input_adjoint'],loss=np.asarray(real['loss']))
            facts=compare_full(got,integer,real,len(case['rows']),self.scope,ordinary)
            subset={}
            if self.scope=='all':
                from credit_float_reference import continuous_credit,parameter_index
                from contract import ELIGIBILITY,TRAINABLE
                timer=time.perf_counter_ns()
                old=continuous_credit(real_params,case['rows'],case['state'],case['targets'],[0]*ELIGIBILITY)
                self.subset_evaluations+=1
                full=np.asarray([real['gradient'][parameter_index(i)] for i in range(TRAINABLE)])
                errors=np.abs(full-old['gradient']);bounds=1e-12+1e-10*np.abs(old['gradient'])
                if np.max(errors/bounds)>1:raise AssertionError('full reverse disagrees with independent temporal eligibility')
                subset={'checks':TRAINABLE,'maximum_absolute_error':float(np.max(errors)),
                        'maximum_acceptance_ratio':float(np.max(errors/bounds)),
                        'wall_ns':time.perf_counter_ns()-timer}
            self.observations[label]=(got,real);self.original_raw[label]=out
            self.record({'case':label,'ok':True,'status':status,'request_sha256':sha(request),'output_sha256':sha(out),
                         'continuous_arrays_sha256':sha(arrays.read_bytes()),'continuous_subset':subset,
                         'integer_reference_wall_ns':integer_ns,'continuous_reverse_wall_ns':continuous_ns,
                         'gradient_q40_sha256':sha(encode(got['gradient'])),**costs,**facts,
                         'harness_wall_ns':time.perf_counter_ns()-started,'harness_cpu_ns':time.process_time_ns()-cpu})
            return got
        except BaseException:
            self.record({'case':label,'ok':False,'request_sha256':sha(request),**costs,
                         'failure':traceback.format_exc(),'harness_wall_ns':time.perf_counter_ns()-started,
                         'harness_cpu_ns':time.process_time_ns()-cpu})
            return None

    def refused(self,label,request,expected,output_bytes=FULL_OUTPUT_WORDS*8):
        try:
            status,out,costs=self.dispatch(label,request,output_bytes)
            self.record({'case':label,'ok':status==expected and out==b'\xa5'*output_bytes,
                         'status':status,'expected_status':expected,'output_unchanged':out==b'\xa5'*output_bytes,
                         'request_sha256':sha(request),'output_sha256':sha(out),**costs})
        except BaseException:self.record({'case':label,'ok':False,'failure':traceback.format_exc()})
