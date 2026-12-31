"""Exact fixed-endpoint affine lift; no model, file, optimizer or float calls."""
from fractions import Fraction
from affine_contract import (VERSION, MAX_D, MAX_M, MAX_K, LiftError, Work,
                             begin_trace, context, matrix, need, problem_digest,
                             decode_stored_f32)
from affine_linear import (ZERO, dot, gram, lift, matrix_add, matrix_sub,
                           response, solve_gram, squared)

TWO = Fraction(2)


def check_zero(A, work, label):
    for row in A:
        for value in row:
            t = work.trace
            t['original_constraint_checks_attempted'] = t.get('original_constraint_checks_attempted', 0) + 1
            need(work.eq(value, ZERO), 'INTERNAL_ORIGINAL_CONSTRAINT_' + label)
            t['original_constraint_checks_completed'] = t.get('original_constraint_checks_completed', 0) + 1


def audit_affine_lift(K, P, B, Y, binding, dual=None, stored_f32=None, trace=None):
    trace = begin_trace(trace)
    try:
        work = Work(trace)
        work.stage('input')
        need(type(K) in (list, tuple) and 1 <= len(K) <= MAX_D and
             type(K[0]) in (list, tuple), 'K_SHAPE')
        need(type(P) in (list, tuple) and 1 <= len(P) <= MAX_K, 'P_SHAPE')
        d, m, k = len(K), len(K[0]), len(P)
        need(1 <= m <= MAX_M, 'CONSTRAINT_DIMENSION_CAP')
        blocks = context(binding, d, m, k, stored_f32, trace)
        bound = dict(binding)
        bound['head_row_ids'] = tuple(binding['head_row_ids'])
        bound['physical_blocks'] = blocks
        K = matrix(K, d, m, work, 'K')
        P = matrix(P, k, d, work, 'P')
        B = matrix(B, k, m, work, 'B')
        Y = matrix(Y, k, d, work, 'Y')
        given_dual = None if dual is None else matrix(dual, k, m, work, 'DUAL')
        observed = problem_digest(K, P, B, Y, given_dual, trace)
        need(observed == bound['problem_sha256'], 'PROBLEM_SHA')
        trace['input_hash_validated'] = 1
        trace.update(dimensions={'d': d, 'm': m, 'k': k}, physical_blocks=len(blocks))
        stored = None if stored_f32 is None else decode_stored_f32(stored_f32, k, d, work)
        work.complete('input')
        work.stage('gram_and_rhs')
        G = gram(K, blocks, work)
        q = matrix_sub(B, response(P, K, work), work)
        r = matrix_sub(B, response(Y, K, work), work)
        work.complete('gram_and_rhs')
        work.stage('combined_exact_solve')
        solutions, pivots = solve_gram(G, q + r, work)
        optimal_dual, correction_coefficients = solutions[:k], solutions[k:]
        work.complete('combined_exact_solve')
        work.stage('lift_and_full_constraints')
        optimal_update = lift(optimal_dual, K, work)
        optimum = matrix_add(P, optimal_update, work)
        correction = lift(correction_coefficients, K, work)
        repaired = matrix_add(Y, correction, work)
        check_zero(matrix_sub(response(optimum, K, work), B, work), work, 'OPTIMUM')
        check_zero(matrix_sub(response(repaired, K, work), B, work), work, 'REPAIRED')
        work.complete('lift_and_full_constraints')
        work.stage('exact_objective_and_dual')
        optimum_objective = work.div(squared(optimal_update, work), TWO)
        repaired_update = matrix_sub(repaired, P, work)
        repaired_objective = work.div(squared(repaired_update, work), TWO)
        correction_squared = squared(correction, work)
        correction_pairing = ZERO
        for rhs, coefficients in zip(r, correction_coefficients):
            correction_pairing = work.add(correction_pairing, dot(rhs, coefficients, work))
        need(work.eq(correction_squared, correction_pairing), 'INTERNAL_CORRECTION_NORM')
        optimum_gap = work.sub(repaired_objective, optimum_objective)
        distance_squared = squared(matrix_sub(repaired, optimum, work), work)
        need(work.eq(work.mul(TWO, optimum_gap), distance_squared) and
             work.le(ZERO, optimum_gap), 'INTERNAL_PRIMAL_GAP')
        chosen_dual = optimal_dual if given_dual is None else given_dual
        gram_dual = response(chosen_dual, G, work)
        linear, quadratic = ZERO, ZERO
        for rhs, ell, product in zip(q, chosen_dual, gram_dual):
            linear = work.add(linear, dot(rhs, ell, work))
            quadratic = work.add(quadratic, dot(ell, product, work))
        lower = work.sub(linear, work.div(quadratic, TWO))
        need(work.le(lower, optimum_objective), 'INTERNAL_DUAL_LOWER')
        dual_gap = work.sub(repaired_objective, lower)
        dual_update = optimal_update if given_dual is None else lift(chosen_dual, K, work)
        stationarity = matrix_sub(repaired_update, dual_update, work)
        block_squares = []
        for first, end in blocks:
            local = tuple(tuple(row[first:end]) for row in stationarity)
            block_squares.append(squared(local, work))
        total_blocks = ZERO
        for value in block_squares:
            total_blocks = work.add(total_blocks, value)
        need(work.eq(work.mul(TWO, dual_gap), total_blocks), 'INTERNAL_PHYSICAL_BLOCK_GAP')
        work.complete('exact_objective_and_dual')
        work.stage('provided_stored_bits')
        stored_report = None
        if stored is not None:
            residual = matrix_sub(response(stored, K, work), B, work)
            all_zero = True
            trace['stored_constraint_checks_attempted'] = 0
            trace['stored_constraint_checks_completed'] = 0
            for row in residual:
                for value in row:
                    trace['stored_constraint_checks_attempted'] += 1
                    if not work.eq(value, ZERO):
                        all_zero = False
                    trace['stored_constraint_checks_completed'] += 1
            stored_objective = work.div(squared(matrix_sub(stored, P, work), work), TWO)
            feasible_gap = None
            if all_zero:
                feasible_gap = work.sub(stored_objective, optimum_objective)
                need(work.le(ZERO, feasible_gap), 'INTERNAL_STORED_FEASIBLE_GAP')
            stored_report = {
                'bytes': len(stored_f32), 'sha256': bound['stored_f32_sha256'],
                'values': stored, 'residual_actual_minus_target': residual,
                'equalities_exact': all_zero, 'objective': stored_objective,
                'optimum_gap_only_if_feasible': feasible_gap,
                'cast_relation_verified': False, 'native_output_verified': False,
                'source_lineage_independently_verified': False}
        work.complete('provided_stored_bits')
        result = {
            'schema': 'pft.exact-affine.result.v1', 'version': VERSION,
            'context': bound, 'rank': len(pivots), 'pivot_columns': pivots,
            'gram': G, 'q': q, 'repair_rhs': r,
            'optimal_dual_free_zero': optimal_dual,
            'correction_coefficients_free_zero': correction_coefficients,
            'optimum': optimum, 'correction': correction, 'repaired': repaired,
            'correction_squared_norm': correction_squared,
            'optimum_objective': optimum_objective, 'repaired_objective': repaired_objective,
            'exact_optimum_gap': optimum_gap, 'distance_to_optimum_squared': distance_squared,
            'chosen_dual': chosen_dual, 'dual_lower': lower, 'primal_dual_gap': dual_gap,
            'physical_block_stationarity_squared': tuple(block_squares),
            'all_original_constraints_verified': True,
            'provided_stored_f32': stored_report,
            'scope': {'physical_mu': 1, 'probability_target_reoptimized': False,
                      'provenance_independently_verified': False,
                      'native_outputs_verified': False, 'model_calls': 0,
                      'file_reads': 0, 'claims_distributed_speedup': False}}
        trace.update(status='completed', completed=1, stage='returned')
        return result
    except BaseException as error:
        trace.update(status='failed', completed=0, error_type=type(error).__name__,
                     error_code=str(error) if isinstance(error, LiftError) else 'ORDINARY_EXCEPTION')
        raise
