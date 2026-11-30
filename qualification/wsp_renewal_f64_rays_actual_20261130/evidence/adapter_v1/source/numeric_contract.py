"""Fixed ELF windows plus observation of the original materialized sum inputs.

This is a source/arithmetic contract in an owned, trusted Python process. It is
not an adversarial-host sandbox or hardware instruction-tracing certificate.
"""
import hashlib
from pathlib import Path
import sys

import numpy as np
import fresh_io


def capsule(reader,protocol):
    actual=fresh_io.runtime_record(reader,protocol['numeric_reader_sha256'])
    if {k:v for k,v in actual.items() if k!='mxcsr_hex'}!=protocol['expected_numeric_capsule']:
        raise ValueError('fixed actual numerical capsule')
    expected=protocol['numpy49_binary_review'];extension=Path(np._core._multiarray_umath.__file__).read_bytes()
    if dict(bytes=len(extension),sha256=hashlib.sha256(extension).hexdigest())!=expected['elf']:
        raise ValueError('complete reviewed NumPy ELF')
    for item in expected['functions']:
        lo=item['file_offset'];body=extension[lo:lo+item['function_bytes']]
        if len(body)!=item['function_bytes'] or hashlib.sha256(body).hexdigest()!=item['function_sha256']:
            raise ValueError('exact reviewed add/reduction function window')
    methods=Path(np._core._methods.__file__).read_bytes()
    if dict(bytes=len(methods),sha256=hashlib.sha256(methods).hexdigest())!=protocol['numpy_methods_source']:
        raise ValueError('fixed Python sum wrapper source')
    if (np.add.identity!=0 or np.getbufsize()!=8192
            or np._core._methods.umr_sum.__self__ is not np.add
            or np._core._methods.umr_sum.__name__!='reduce'):
        raise ValueError('default add identity/buffering/reduce entry')
    return dict(capsule=actual,reviewed_function_windows=len(expected['functions']),
        methods_source=protocol['numpy_methods_source'],actual_machine_dispatch_traced=False,
        contract='Both compiled add variants match the fixed tree; contiguous axis49 iterator and identity are source premises, actual Python sum arguments observed per original readout')


class StrictCall:
    def __init__(self,vg,work,budget):
        self.vg,self.work,self.budget=vg,work,budget

    def __call__(self,head,hidden):
        if (head.dtype!=np.dtype('<f8') or head.shape!=(4,49) or not head.flags.c_contiguous
                or hidden.dtype!=np.dtype('<f8') or hidden.ndim!=2 or hidden.shape[1]!=49
                or not hidden.flags.c_contiguous or sys.getprofile() is not None):
            raise ValueError('owned original contiguous readout inputs and unprofiled interpreter')
        code=np._core._methods._sum.__code__;seen=[]
        def observe(frame,event,_arg):
            if event=='call' and frame.f_code is code:
                self.work['original_sum_calls_observed']=self.work.get('original_sum_calls_observed',0)+1
                self.budget();local=frame.f_locals;a=local['a']
                if (type(a)is not np.ndarray or a.dtype!=np.dtype('<f8') or a.ndim!=3
                        or a.shape[1:]!=(4,49) or not 1<=a.shape[0]<=256 or not a.flags.c_contiguous
                        or a.strides[-2:]!=(392,8) or local['axis']!=-1 or local['dtype'] is not None
                        or local['out'] is not None or local['keepdims'] is not False
                        or local['initial'] is not np._NoValue or local['where'] is not np._NoValue):
                    raise ValueError('actual original sum did not enter reviewed width49 path')
                seen.append(a.shape[0])
        try:
            sys.setprofile(observe)
            result=self.vg.strict_scores(head,hidden)
        finally:
            sys.setprofile(None)
        if seen!=[min(256,len(hidden)-i) for i in range(0,len(hidden),256)]:
            raise ValueError('complete original materialized49 sum call sequence')
        self.work['original_sum_contexts_verified']=self.work.get('original_sum_contexts_verified',0)+len(seen)
        self.work['original_sum_rows_verified']=self.work.get('original_sum_rows_verified',0)+sum(seen)
        return result
