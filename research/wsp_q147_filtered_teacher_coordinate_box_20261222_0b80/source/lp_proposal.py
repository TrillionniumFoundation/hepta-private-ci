"""Unexecuted single-LP float proposal; never a feasibility authority."""
import sys
import time
import warnings

OPTIONS = dict(presolve=True, time_limit=55.0, maxiter=200000,
    primal_feasibility_tolerance=1e-10, dual_feasibility_tolerance=1e-10,
    simplex_dual_edge_weight_strategy='steepest-devex', threads=1)
EXPECTED_THREAD_WARNING = [dict(category='OptimizeWarning',
    message="Unrecognized options detected: {'threads': 1}. These will be passed to HiGHS verbatim.")]


def propose_once(data, columns, rowptr, bounds, objective, nonzero_directions):
    """Only an isolated solver process may call this after exact input sealing.

    The reviewed launcher must impose one CPU, whole60/61CPU and90wall,
    active832MiB AS within the complete process-tree1GiB envelope,
    one once-lock, and pinned SciPy/HiGHS dependency bytes.
    The source remains unexecuted until that complete envelope is approved.
    """
    import numpy as np
    import scipy
    from scipy.sparse import csr_matrix
    from scipy.optimize import linprog

    def need(ok, message):
        if not ok:
            raise ValueError(message)
    need(type(nonzero_directions) is list and len(nonzero_directions) == 147 and
         all(type(x) is bool for x in nonzero_directions), 'exact direction metadata')
    need(isinstance(data, np.ndarray) and data.dtype == np.dtype('<f8') and data.ndim == 1 and
         data.flags.c_contiguous and len(data) <= 10494330, 'bounded sealed float64 CSR data')
    need(isinstance(columns, np.ndarray) and columns.dtype == np.dtype('<i4') and
         columns.shape == data.shape and columns.flags.c_contiguous, 'sealed int32 CSR columns')
    need(isinstance(rowptr, np.ndarray) and rowptr.dtype == np.dtype('<i4') and rowptr.ndim == 1 and
         rowptr.flags.c_contiguous and 1 <= len(rowptr) <= 107086, 'sealed int32 row pointers')
    rows = len(rowptr)-1
    need(isinstance(bounds, np.ndarray) and bounds.dtype == np.dtype('<f8') and bounds.shape == (rows,) and
         bounds.flags.c_contiguous, 'one contiguous bound per original row')
    need(isinstance(objective, np.ndarray) and objective.dtype == np.dtype('<f8') and objective.shape == (147,) and
         objective.flags.c_contiguous, 'fixed contiguous retention weights')
    need(np.isfinite(data).all() and np.isfinite(bounds).all() and np.isfinite(objective).all(), 'finite encoding')
    need(rowptr[0] == 0 and rowptr[-1] == len(data) and np.all(rowptr[1:] >= rowptr[:-1]) and
         np.all(rowptr[1:]-rowptr[:-1] <= 98), 'complete bounded row extents')
    need(np.all((0 <= columns) & (columns < 147)) and np.all(data != 0), 'valid nonzero coordinates')
    need(all(bool(objective[j] > 0) == nonzero_directions[j] for j in range(147)), 'no erased positive weights')
    for row in range(rows):
        indices = columns[rowptr[row]:rowptr[row+1]]
        need(np.all(indices[1:] > indices[:-1]), 'unique sorted row coordinates')
    matrix = csr_matrix((data, columns, rowptr), shape=(rows, 147), copy=False)
    limits = [(0.0, 1.0) if active else (0.0, 0.0) for active in nonzero_directions]
    cpu0, wall0 = time.process_time(), time.monotonic()
    messages = []
    def warning_sink(message, category, filename, lineno, file=None, line=None):
        need(len(messages) < 64, 'warning count pre-allocation cap')
        text, kind = str(message), category.__name__
        need(len(text) <= 4096 and len(kind) <= 128, 'warning extent; no truncation')
        messages.append(dict(category=kind, message=text))
    with warnings.catch_warnings():
        warnings.simplefilter('always')
        warnings.showwarning = warning_sink
        answer = linprog(-objective, A_ub=matrix, b_ub=bounds, bounds=limits,
            method='highs-ds', options=dict(OPTIONS))
    cpu_seconds, wall_seconds = time.process_time()-cpu0, time.monotonic()-wall0
    point = None
    if answer.x is not None:
        value = np.asarray(answer.x)
        need(value.dtype == np.dtype('<f8') and value.shape == (147,) and
             np.isfinite(value).all(), 'complete finite solver point')
        point = [float(x).hex() for x in value]
    dual = None
    inequality = getattr(answer, 'ineqlin', None)
    if inequality is not None and getattr(inequality, 'marginals', None) is not None:
        value = np.asarray(inequality.marginals)
        need(value.dtype == np.dtype('<f8') and value.shape == (rows,) and
             np.isfinite(value).all(), 'complete finite inequality marginal axis')
        dual = [float(x).hex() for x in value]
    message = str(answer.message)
    need(len(message) <= 8192, 'bounded complete solver status message')
    return dict(method='scipy.optimize.linprog(method=highs-ds)',
        status=int(answer.status), success=bool(answer.success), message=message,
        iterations=int(answer.nit), crossover_iterations=int(getattr(answer, 'crossover_nit', 0)),
        options=dict(OPTIONS), warnings=messages, point_f64_hex=point,
        inequality_marginals_f64_hex=dual, rows=rows, nonzeros=len(data), variables=147,
        library_versions=dict(python=sys.version, numpy=np.__version__, scipy=scipy.__version__),
        proposal_call_cpu_seconds=cpu_seconds, proposal_call_wall_seconds=wall_seconds,
        eligible_for_exact_check=point is not None and messages == EXPECTED_THREAD_WARNING,
        native_threads_requested=1,
        exact_frontend_passthrough_warning_only=messages == EXPECTED_THREAD_WARNING,
        native_worker_thread_count_not_measured=True,
        point_clipped=False, solver_calls=1, exact_feasibility_proven=False,
        actual_producer_checked=False, exact_optimality_proven=False,
        model_infeasibility_proven=False, retained_candidate=None)
