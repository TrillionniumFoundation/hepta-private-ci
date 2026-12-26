"""Floating LP suggestions only. No floating result is a certificate."""
import math
import warnings


OPTIONS = {'presolve': True, 'time_limit': 0.5, 'maxiter': 10000,
           'dual_feasibility_tolerance': 1e-9,
           'primal_feasibility_tolerance': 1e-9,
           'simplex_dual_edge_weight_strategy': 'steepest-devex',
           'threads': 1, 'parallel': False, 'disp': False}


class Proposer:
    def __init__(self, graph):
        import numpy as np
        import scipy
        from scipy.optimize import linprog
        from scipy.sparse import csc_matrix
        from threadpoolctl import threadpool_info, threadpool_limits
        self.np, self.linprog = np, linprog
        self.limits = threadpool_limits(limits=1)
        self.environment = {'numpy': np.__version__, 'scipy': scipy.__version__,
                            'threadpools': threadpool_info(),
                            'method': 'highs-ds', 'options': dict(OPTIONS),
                            'numeric_values_are_only_proposals': True}
        rows, columns, values = [], [], []
        for j, col in enumerate(graph['columns']):
            for i, coefficient in col:
                rows.append(i);columns.append(j);values.append(float(coefficient))
        self.flow = csc_matrix((np.asarray(values, dtype=np.float64), (rows, columns)),
                               shape=(len(graph['nu']), len(graph['columns'])))
        self.nu = np.asarray(list(map(float, graph['nu'])), dtype=np.float64)
        if not np.isfinite(self.flow.data).all() or not np.isfinite(self.nu).all():
            raise ValueError('NONFINITE_FLOAT_FLOW')

    def arrays(self, problem):
        np = self.np
        objective = np.asarray([-float(v) for v in problem['c']], dtype=np.float64)
        inequalities = np.asarray([[float(v) for v in row] for row in problem['A']], dtype=np.float64)
        bound = np.asarray(list(map(float, problem['b'])), dtype=np.float64)
        if not all(np.isfinite(x).all() for x in (objective, inequalities, bound)):
            raise ValueError('NONFINITE_FLOAT_LP')
        return objective, inequalities, bound

    def suggest(self, arrays):
        objective, inequalities, bound = arrays
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter('always')
            result = self.linprog(objective, A_ub=inequalities, b_ub=bound,
                                  A_eq=self.flow, b_eq=self.nu, bounds=(0, None),
                                  method='highs-ds', options=dict(OPTIONS))
        record = {'status': int(result.status), 'success_reported_by_solver': bool(result.success),
                  'simplex_iterations_reported': int(result.nit) if result.nit is not None else None,
                  'crossover_iterations_reported': int(result.crossover_nit)
                    if getattr(result, 'crossover_nit', None) is not None else None,
                  'message': str(result.message)[:1024],
                  'warnings': [str(x.message)[:1024] for x in captured][:8],
                  'primal_controller_constructed': False}
        equality = getattr(getattr(result, 'eqlin', None), 'marginals', None)
        inequality = getattr(getattr(result, 'ineqlin', None), 'marginals', None)
        if equality is None or inequality is None:
            record['dual_words_available'] = False
            return record, None
        equality, inequality = list(map(float, equality)), list(map(float, inequality))
        if len(equality) != 396 or len(inequality) != 3 or not all(
                math.isfinite(v) for v in equality + inequality):
            record['dual_words_available'] = False
            record['invalid_dual_shape_or_nonfinite'] = True
            return record, None
        record['dual_words_available'] = True
        return record, (equality, inequality)
