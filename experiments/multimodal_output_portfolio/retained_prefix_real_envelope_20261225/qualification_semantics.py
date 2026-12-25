"""Two declared synthetic envelopes and finite binary64 word semantics."""
from fractions import Fraction as F
from interval_core import point
from geometry import softmax_boxes
from model_contract import Context, FrozenHead, LOW, SPAN, VISIBLE, MISSING, dyadic_word
from word_io import admit
from envelope import context_envelope, aggregate
from qualification_policy import constant_head_oracle


def fixture(optimistic=False):
    observed = (F(0),)*64
    target = tuple(F(0) if j in VISIBLE else (F(1) if optimistic else F(1, 2)) for j in range(64))
    context = Context(observed, (LOW+SPAN/2,)*8, (F(0),)*5, (0, 1, 2),
                      (target,)*3, (F(1, 3),)*3, F(1))
    weights = tuple(tuple(F(16) if optimistic and j == 0 and k >= 10 else F(0)
                         for k in range(42)) for j in range(8))
    head = FrozenHead(weights, (F(0),)*42, ((F(0),)*3,)*15, (F(0),)*3)
    return (context,), head


def check(engine, store):
    words = ((0x0000000000000000, F(0)), (0x8000000000000000, F(0)),
             (0x3ff0000000000000, F(1)), (0xbff0000000000000, F(-1)),
             (0x3fe0000000000000, F(1, 2)), (0x0000000000000001, F(1, 2**1074)),
             (0x7fefffffffffffff, F((2**53-1)*2**971)))
    for index, (word, expected) in enumerate(words):
        actual = dyadic_word(word)
        store.event('word_case_returned', index=index, word=hex(word), actual=actual, expected=expected)
        assert actual == expected
    rare = softmax_boxes(engine, ((F(0), F(16), F(-16)),)*5,
                         (F(0),)*3, (point(-1),)*5)
    store.event('rare_contrast_box_returned', boxes=rare,
                explanation='Exact negative exponential lower endpoint may be zero; opposite exponent branch is retained')
    assert rare[2].lo > F(1, 2)
    assert rare[0].hi < F(1, 2**79) and rare[1].hi < F(1, 2**79)
    assert sum(p.lo for p in rare) <= 1 <= sum(p.hi for p in rare)
    results = []
    for index, optimistic in enumerate((False, True)):
        contexts, head = fixture(optimistic)
        admit(contexts, head, 1)
        store.save_json('qualification/synthetic_input_'+str(index)+'.json',
                        {'contexts': [c.__dict__ for c in contexts], 'head': head.__dict__})
        store.event('synthetic_envelope_started', index=index, optimistic=optimistic)
        row = context_envelope(engine, contexts[0], head, index)
        if not optimistic:
            constant_head_oracle(row, store)
        result = aggregate(engine, [row])
        store.save_json('qualification/synthetic_result_'+str(index)+'.json', result)
        expected = 'not_excluded' if optimistic else 'excluded_real_profile'
        store.event('synthetic_envelope_returned', index=index, result=result, expected_status=expected)
        assert result['status'] == expected
        assert result['machine_enclosure'] == 'not_established'
        results.append(result)
    return {'binary64_words': len(words), 'rare_contrast_boxes': 1, 'synthetic_envelopes': len(results),
            'claims': 'The optimistic envelope is not a witness of reachable parameters'}
