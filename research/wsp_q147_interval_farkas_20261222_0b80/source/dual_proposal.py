"""One independent normalized box-separator LP; never rerun the primal LP."""
import math
import sys
import time
import warnings

OPTIONS=dict(presolve=True,time_limit=20.0,maxiter=200000,
    primal_feasibility_tolerance=1e-10,dual_feasibility_tolerance=1e-10,
    simplex_dual_edge_weight_strategy='steepest-devex',threads=1)
EXPECTED_WARNINGS=[dict(category='OptimizeWarning',
    message="Unrecognized options detected: {'threads': 1}. These will be passed to HiGHS verbatim.")]


def propose(data_raw,columns_raw,rowptr_raw,bounds_raw,*,rows,columns):
    import numpy as np
    import scipy
    from scipy.sparse import csr_matrix,hstack,eye
    from scipy.optimize import linprog
    from interval_farkas import decode_csr,need

    shape=decode_csr(data_raw,columns_raw,rowptr_raw,bounds_raw,rows=rows,columns=columns)
    data=np.frombuffer(data_raw,dtype='<f8')
    indices=np.frombuffer(columns_raw,dtype='<i4')
    pointers=np.frombuffer(rowptr_raw,dtype='<i4')
    rhs=np.frombuffer(bounds_raw,dtype='<f8')
    original=csr_matrix((data,indices,pointers),shape=(rows,columns),copy=False)
    # t >= -A^T lambda, sum(lambda)=1, lambda,t>=0.
    inequalities=hstack((-original.T,-eye(columns,format='csr')),format='csr')
    equality=csr_matrix((np.ones(rows,dtype='<f8'),np.arange(rows,dtype='<i4'),
        np.array([0,rows],dtype='<i4')),shape=(1,rows+columns))
    objective=np.concatenate((rhs,np.ones(columns,dtype='<f8')))
    messages=[]
    def sink(message,category,filename,lineno,file=None,line=None):
        need(len(messages)<64,'fixed warning allocation bound')
        text,kind=str(message),category.__name__
        need(len(text)<=4096 and len(kind)<=128,'complete bounded warning')
        messages.append(dict(category=kind,message=text))
    cpu0,wall0=time.process_time(),time.monotonic()
    with warnings.catch_warnings():
        warnings.simplefilter('always');warnings.showwarning=sink
        answer=linprog(objective,A_ub=inequalities,b_ub=np.zeros(columns,dtype='<f8'),
            A_eq=equality,b_eq=np.ones(1,dtype='<f8'),bounds=(0.0,None),
            method='highs-ds',options=dict(OPTIONS))
    cpu,wall=time.process_time()-cpu0,time.monotonic()-wall0
    raw=None;point=None
    if answer.x is not None:
        point=np.asarray(answer.x)
        need(point.dtype==np.dtype('<f8') and point.shape==(rows+columns,) and
            np.isfinite(point).all(),'full finite returned dual proposal')
        raw=point[:rows].astype('<f8',copy=False).tobytes()
    message=str(answer.message);need(len(message)<=8192,'complete solver status')
    reported_fun=getattr(answer,'fun',None)
    fun=None if reported_fun is None else float(reported_fun)
    need(fun is None or math.isfinite(fun),'finite optional reported float objective')
    metadata=dict(complete=True,method='one normalized dual scipy linprog highs-ds',
        solver_calls=1,previous_primal_attempts_started=2,primal_replayed=False,
        status=int(answer.status),success=bool(answer.success),message=message,
        iterations=int(answer.nit),reported_objective_f64_hex=None if fun is None else fun.hex(),
        options=dict(OPTIONS),warnings=messages,lambda_available=raw is not None,
        exact_check_eligible=raw is not None and messages==EXPECTED_WARNINGS,
        lambda_words=rows,auxiliary_t_words=columns,lambda_clipped=False,
        original_rows=rows,original_columns=columns,original_nonzeros=shape['nonzeros'],
        dual_variables=rows+columns,dual_inequalities=columns,dual_equalities=1,
        proposal_call_cpu_seconds=cpu,proposal_call_wall_seconds=wall,
        versions=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__),
        native_threads_requested=1,native_worker_thread_count_not_measured=True,
        exact_original_box_infeasibility_proven=False,weight_candidate_produced=False)
    # Full t and reported objective are observations only, never proof inputs.
    metadata['returned_point_f64_hex']=None if point is None else [float(x).hex() for x in point]
    return metadata,raw
