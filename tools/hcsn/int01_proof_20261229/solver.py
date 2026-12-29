"""Small SMT-LIB2 bridge to the already installed native Z3 library. One context per query."""
import ctypes as c
import ctypes.util
from hashlib import sha256
from pathlib import Path
import resource


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return sha256(b).hexdigest()


class Z3:
    def __init__(self):
        self.lib=c.CDLL(c.util.find_library('z3') or 'libz3.so.4')
        def bind(name,args,result):
            fn=getattr(self.lib,'Z3_'+name)
            fn.argtypes=args
            fn.restype=result
            return fn
        p=c.c_void_p
        self.version=bind('get_full_version',[],c.c_char_p)().decode()
        self.config=bind('mk_config',[],p)
        self.context=bind('mk_context',[p],p)
        self.free=bind('del_config',[p],None)
        self.close=bind('del_context',[p],None)
        self.evaluate=bind('eval_smtlib2_string',[p,c.c_char_p],c.c_char_p)
        self.error_type=c.CFUNCTYPE(None,p,c.c_uint)
        self.set_handler=bind('set_error_handler',[p,self.error_type],None)

    def solve(self,script):
        cfg=self.config()
        ctx=self.context(cfg)
        self.free(cfg)
        errors=[]
        handler=self.error_type(lambda _,code:errors.append(code))
        self.set_handler(ctx,handler)
        try:
            raw=self.evaluate(ctx,script.encode())
            answer=raw.decode() if raw else ''
            need(not errors and 'error' not in answer,('SMT error',answer[:300],errors))
            return answer.strip().splitlines()
        finally:
            self.close(ctx)


class Obligations:
    def __init__(self,export=None,*,timeout=5000):
        self.engine=Z3()
        self.results={}
        self.export=export
        self.timeout=timeout
        if export is not None:
            export.mkdir(parents=True,exist_ok=True)

    def check(self,name,logic,declarations,guards,claims,*,ring=False):
        need(name not in self.results and claims,'nonempty named obligations')
        lines=[f'(set-option :timeout {self.timeout})','(set-option :smt.random_seed 0)',
               '(set-option :smt.threads 1)',f'(set-logic {logic})',*declarations]
        lines.extend(f'(assert {x})' for x in guards)
        lines.extend(['(check-sat)','(assert (not (and',*claims,')))'])
        lines.append('(check-sat-using (then (using-params simplify :som true) smt))' if ring else '(check-sat)')
        script='\n'.join(lines)+'\n'
        if self.export is not None:
            (self.export/(name+'.smt2')).write_text(script)
        response=self.engine.solve(script)
        need(response==['sat','unsat'],(name,response))
        self.results[name]=dict(logic=logic,premise=response[0],counterexample=response[1],
                                claims=len(claims),smt2=sha(script.encode()))
