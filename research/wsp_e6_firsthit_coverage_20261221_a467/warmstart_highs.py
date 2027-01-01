"""Use the existing HiGHS full-primal setSolution interface, without a new solver."""
from types import SimpleNamespace
import math
import numpy as np
from scipy.optimize._highspy import _core as H

def solve(c,integrality,bounds,constraints,seed,seconds):
    a=constraints.A.tocsc();n=len(c);m=a.shape[0]
    lp=H.HighsLp();lp.num_col_=n;lp.num_row_=m
    lp.col_cost_=c;lp.col_lower_=bounds.lb;lp.col_upper_=bounds.ub
    lp.row_lower_=constraints.lb;lp.row_upper_=constraints.ub
    lp.a_matrix_.num_col_=n;lp.a_matrix_.num_row_=m
    lp.a_matrix_.format_=H.MatrixFormat.kColwise
    lp.a_matrix_.start_=a.indptr.astype(np.int32)
    lp.a_matrix_.index_=a.indices.astype(np.int32)
    lp.a_matrix_.value_=a.data
    lp.integrality_=[H.HighsVarType(int(v)) for v in integrality]
    engine=H._Highs()
    for name,value in [('threads',1),('time_limit',float(seconds)),('mip_rel_gap',0.),('presolve','on'),('output_flag',True)]:
        assert engine.setOptionValue(name,value)==H.HighsStatus.kOk,(name,value)
    assert engine.passModel(lp)==H.HighsStatus.kOk
    given=H.HighsSolution();given.col_value=seed.tolist();given.row_value=(a@seed).tolist();given.value_valid=True
    accepted=engine.setSolution(given)
    assert accepted==H.HighsStatus.kOk,'existing setSolution rejected supplied full primal'
    before=engine.getSolution();start=dict(setSolution_status=str(accepted),value_valid=bool(before.value_valid),
        input_columns=n,input_rows=m,column_word_equal=np.asarray(before.col_value,dtype='<f8').tobytes()==np.asarray(seed,dtype='<f8').tobytes())
    assert start['column_word_equal'] and start['value_valid']
    status=engine.run();summary=engine.getInfo();solution=engine.getSolution();model_status=engine.getModelStatus()
    value=float(summary.objective_function_value)
    valid=bool(solution.value_valid) and math.isfinite(value)
    def finite(x):
        x=float(x);return x if math.isfinite(x) else None
    return SimpleNamespace(success=model_status==H.HighsModelStatus.kOptimal,
        status=int(model_status),message=engine.modelStatusToString(model_status),
        fun=value if valid else None,x=np.asarray(solution.col_value,dtype=np.float64) if valid else None,
        mip_dual_bound=finite(summary.mip_dual_bound),mip_gap=finite(summary.mip_gap),
        mip_node_count=int(summary.mip_node_count),warm_start=start,
        native_run_status=str(status),primal_solution_status=int(summary.primal_solution_status))
