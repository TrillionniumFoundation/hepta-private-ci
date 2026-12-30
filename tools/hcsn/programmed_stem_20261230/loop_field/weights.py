"""Directly assigned COO connection templates for a recurrent integer ReLU block."""
from pathlib import Path
import json

LIMIT = 1024
COUNT = LIMIT + 1
HIT_MAX = LIMIT * COUNT
BOUND = 1 + 8 * LIMIT * COUNT
HERE = Path(__file__).resolve().parent


def compiled():
    # Dimensions are scalar or vector. Broadcast, summation and identity are linear.
    # The only non-constant column is the fixed row coordinate on a bias edge.
    L, K, M, B = LIMIT, COUNT, HIT_MAX, BOUND
    inputs = dict(score=K, left=K, ident=K, cursor=1, pulse=1,
                  one=1, start=1, end=1, weight=1, is_hit=1, tag=1, reverse=1)
    layers = [
        dict(
            return_cursor=[1, dict(cursor=1, reverse=L, one=-L)],
            hold_cursor=[1, dict(cursor=1, reverse=-L)],
            src_hi=[K, dict(start=1, one='-index')],
            src_lo=[K, dict(start=-1, one='index')],
        ),
        dict(
            src=[K, dict(one=1, src_hi=-1, src_lo=-1)],
            dst_hi=[K, dict(end=1, return_cursor=1, one='-index')],
            dst_lo=[K, dict(end=-1, return_cursor=-1, one='index')],
        ),
        dict(
            dst=[K, dict(one=1, dst_hi=-1, dst_lo=-1)],
            read_score=[K, dict(score=1, src=B, one=-B)],
        ),
        dict(
            old=[K, dict(score=1, dst=B, one=-B)],
            back_left=[K, dict(left=1, dst=L, reverse=L, one=-2*L)],
            back_tag=[K, dict(ident=1, dst=M, reverse=M, one=-2*M)],
            offer=[1, dict(read_score=1, end=K, start=-K, weight=K, one=-K,
                           is_hit=-(8*K+1))],
        ),
        dict(
            gain=[1, dict(offer=1, old=-1)],
            above=[1, dict(offer=1, old=-1, one=-1)],
        ),
        dict(write=[K, dict(dst=1, gain=1, above=-1, one=-1)]),
        dict(
            keep_score=[K, dict(score=1, write=-B)],
            put_score=[K, dict(offer=1, write=B, one=-B)],
            keep_left=[K, dict(left=1, write=-L)],
            put_left=[K, dict(start=1, write=L, one=-L)],
            keep_tag=[K, dict(ident=1, write=-M)],
            put_tag=[K, dict(tag=1, write=M, one=-M)],
        ),
        dict(
            next_score=[K, dict(keep_score=1, put_score=1)],
            next_left=[K, dict(keep_left=1, put_left=1)],
            next_ident=[K, dict(keep_tag=1, put_tag=1)],
            next_cursor=[1, dict(hold_cursor=1, back_left=1)],
            next_pulse=[1, dict(back_tag=1)],
        ),
    ]
    return dict(schema='hepta.loop-field.relu.v1', inputs=inputs, layers=layers,
                capacity=L, hit_capacity=M, score_bound=B)


def canonical():
    # Preserve ABI order.
    return json.dumps(compiled(), indent=1) + '\n'


def load(variant='loop'):
    raw = (HERE/'WEIGHTS.json').read_text(encoding='utf8')
    if raw != canonical():
        raise ValueError('weight template mismatch')
    out = json.loads(raw)
    offer = out['layers'][3]['offer'][1]
    if variant == 'flat':
        # Replace every real edge's weight by 10. Skips stay neutral.
        offer.update(weight=0, is_hit=2*COUNT-1)
    elif variant == 'local':
        # Delete prefix-score feedback, leave a nonzero sentinel for empty prefixes.
        offer.update(read_score=0, one=1-COUNT)
    elif variant == 'last_tie':
        out['layers'][4]['gain'][1]['one'] = 1
        out['layers'][4]['above'][1]['one'] = 0
    elif variant != 'loop':
        raise ValueError('unknown variant')
    return out


if __name__ == '__main__':
    print(canonical(), end='')
