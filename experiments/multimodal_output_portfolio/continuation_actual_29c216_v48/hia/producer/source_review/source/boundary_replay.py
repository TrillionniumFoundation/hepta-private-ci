"""Fixed eight-law comparison using actual newly-issued HIA tapes.

No original Rust process, model, codec, target, scalar risk or cubic is called.
Actual HIA service construction and current acquire/release remain with root.
"""
from boundary_origin import (PRIMAL_NAMES, REVERSE_NAMES, need, token,
                             values, fword, extract_boundary)
from hia_law_client import HIALawClient


class BoundaryWordMismatch(ValueError):
    def __init__(self, report):
        super().__init__('Actual HIA and retained Rust boundary words differ')
        self.report = report


def replay_saved_boundary(callbacks, origin, client, *, retain):
    """Exactly 8 LINEARIZE + 8 VJP, or a retained stopped prefix.

    Eight mixed seeds are copied from real old requests. Reverse uses this
    new client's actual forward tape; old Rust expected words are never
    installed as output, tape or executable code. A mismatch is not rounded
    away and no tolerance/fallback/retry is selected after seeing outputs.
    """
    need(callable(retain), 'Complete return retainer')
    need(type(client) is HIALawClient and not client.failed and not client.closed
         and client.sequence == 0 and not client.contexts, 'Fresh admitted actual HIA port')
    primals = []; forward = []; reverse = []
    error = None
    try:
        # Accept original callback values, not a caller-assembled expected table.
        # The full metadata/wire origin join is mandatory before any invocation.
        dataset = extract_boundary(callbacks, origin, retain=retain)
        retain('hia_boundary.replay_input', dataset)
        before = token(dataset)
        for i, row in enumerate(dataset['rows']):
            need(token(dataset) == before and (row['row'],row['mode']) == (i//4,i%4),
                 'Unchanged fixed row-major source')
            retain('hia_boundary.forward.request', {'index':i,'conditioning_digest':row['conditioning_digest'],
                'input_words':row['input_words'],'original_handle':row['original_handle']})
            actual = client.linearize(row['conditioning_digest'], *values(row['input_words']))
            retain('hia_boundary.forward.return', {'index':i,'actual':actual})
            observed = tuple(fword(actual[k]) for k in PRIMAL_NAMES)
            comparisons = tuple({'field':k,'rust_word':old,'hia_word':new,'word_equal':old == new}
                for k,old,new in zip(PRIMAL_NAMES,row['rust_primal_words'],observed))
            need(len(comparisons) == 13, 'All original thirteen fields')
            forward.append({'index':i,'comparisons':comparisons,'actual':actual})
            primals.append(actual)
        for i, (row, primal) in enumerate(zip(dataset['rows'],primals)):
            need(token(dataset) == before, 'Unchanged saved mixed seeds and original returns')
            retain('hia_boundary.reverse.request', {'index':i,'actual_hia_primal':primal,
                'seed_words':row['seed_words'],'old_rust_handle':row['original_handle']})
            actual = client.vjp(primal, *values(row['seed_words']))
            retain('hia_boundary.reverse.return', {'index':i,'actual':actual})
            observed = tuple(fword(actual[k]) for k in REVERSE_NAMES)
            comparisons = tuple({'field':k,'rust_word':old,'hia_word':new,'word_equal':old == new}
                for k,old,new in zip(REVERSE_NAMES,row['rust_reverse_words'],observed))
            need(len(comparisons) == 8, 'All original eight adjoint fields')
            reverse.append({'index':i,'comparisons':comparisons,'actual':actual})
        need(client.sequence == 16 and len(client.contexts) == 8 and token(dataset) == before,
             'Exactly sixteen new numerical invocations on eight actual tapes')
        unequal = tuple({'phase':phase,'index':row['index'],**c}
            for phase,rows in (('forward',forward),('reverse',reverse))
            for row in rows for c in row['comparisons'] if not c['word_equal'])
        report = {'schema':'ndu.hia.eight-original-laws.actual-word-comparison.v1',
            'passed':not unequal,'origin':dataset['origin'],'hia_binding':client.public_binding(),
            'forward':tuple(forward),'reverse':tuple(reverse),'unequal_words':unequal,
            'fields_compared':168,'new_forward_invocations':8,'new_vjp_invocations':8,
            'new_rust_invocations':0,'new_model_calls':0,'new_target_reads':0,
            'new_codec_calls':0,'original_Rust_process_replayed':False,
            'new_hia_forward_on_saved_numeric_inputs':True,
            'full_400state_or_C0_native_claimed':False,
            'all_input_refinement_claimed':False,'performance_benefit_claimed':False}
        retain('hia_boundary.complete_comparison',report)
        if unequal: raise BoundaryWordMismatch(report)
        return report
    except BaseException as exc:
        error = exc; client.failed = True
        try:
            retain('hia_boundary.failed_prefix',{'type':type(exc).__name__,'message':str(exc),
                'complete_forward_returns':len(forward),'complete_reverse_returns':len(reverse),
                'actual_client_commands':client.sequence,'actual_client_contexts':len(client.contexts),
                'automatic_retry':False})
        except BaseException as secondary:
            exc.add_note('Complete failure-prefix retention failed: '+repr(secondary))
        raise
    finally:
        # This closes only the Python tape issuer. Root must release the actual
        # service leases through its public owner; close cannot fake release.
        try: client.close()
        except BaseException as closing:
            if error is None: raise
            error.add_note('HIA client terminal retention failed: '+repr(closing))

