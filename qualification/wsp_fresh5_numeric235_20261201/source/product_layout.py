"""Observe the original Python reduction wrapper; do not replace its arithmetic."""
import sys
import numpy as np

class ProductLayout:
    def __init__(self, kind, rows, work):
        self.kind,self.rows,self.work=kind,rows,work
        self.observed=0
    def __enter__(self):
        if sys.getprofile() is not None: raise ValueError("exclusive reduction observer")
        from numpy._core import _methods
        self.code=_methods._sum.__code__
        width,channels,chunk=(85,48,128) if self.kind=="hidden" else (49,4,256)
        self.expected=[min(chunk,self.rows-lo) for lo in range(0,self.rows,chunk)]
        def callback(frame,event,arg):
            if event!="call" or frame.f_code is not self.code: return
            local=frame.f_locals;arr=local.get("a")
            self.work["sum_wrapper_calls_observed"]=self.work.get("sum_wrapper_calls_observed",0)+1
            entry=dict(kind=self.kind,ordinal=self.observed,
                shape=None if not isinstance(arr,np.ndarray) else list(arr.shape),
                strides=None if not isinstance(arr,np.ndarray) else list(arr.strides))
            self.work["last_sum_wrapper"]=entry
            if (self.observed>=len(self.expected) or type(arr) is not np.ndarray
                    or arr.dtype!=np.dtype("<f8") or not arr.flags.c_contiguous
                    or arr.shape!=(self.expected[self.observed],channels,width)
                    or arr.strides[-1]!=8 or local.get("axis")!=-1
                    or local.get("dtype") is not None or local.get("out") is not None
                    or local.get("keepdims") is not False or local.get("where") is not True
                    or local.get("initial") is not np._NoValue):
                raise ValueError("actual original product/reduce layout differs")
            self.observed+=1
        sys.setprofile(callback)
        return self
    def __exit__(self,typ,value,tb):
        sys.setprofile(None)
        return False
    def complete(self):
        if self.observed!=len(self.expected):
            raise ValueError("all original reduction chunks must be observed")
