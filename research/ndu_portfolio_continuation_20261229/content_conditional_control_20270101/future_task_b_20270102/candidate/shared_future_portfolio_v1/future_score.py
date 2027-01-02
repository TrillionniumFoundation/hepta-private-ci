"""Score supplied committed bytes; this helper grants no owner authority."""
from fractions import Fraction
import hashlib
import struct
from shared_capture_conditional_data_v1.score_core import mse, unpack_output
from shared_capture_conditional_selector_v1.return_contract import digest
from .future_catalog import all_plans
from .future_contract import SCORE_SPEC, target_vectors


def score_outputs(output, entries, future, future_pin, plan):
    plans = {p['key']: p for p in all_plans()}
    if type(plan) is not dict or plan.get('key') not in plans or plan != plans[plan['key']]:
        raise ValueError('one unchanged new future-task plan')
    if type(output) is not bytes or len(output) > 52288 or type(entries) is not list:
        raise ValueError('bounded actual output and ordered entries')
    if (type(future) is not bytes or len(future) != 12288 or
            type(future_pin) is not dict or set(future_pin) != {'bytes', 'sha256'} or
            future_pin != {'bytes': len(future), 'sha256': hashlib.sha256(future).hexdigest()}):
        raise ValueError('original same-capture future identity')
    expected = []
    if plan['image_mode'] != 'absent':
        expected.append(('image', 4, (1, 28, 28), 3136, 0))
    expected.extend(('video', 4+k, (1, 3, 32, 32), 12288, 1+k) for k in range(plan['video']))
    if len(entries) != len(expected):
        raise ValueError('all and only the selected emissions')
    image_target, video_targets = target_vectors(future)
    targets, losses, cursor = (image_target, *video_targets), [1.0]*5, 0
    for entry, (kind, frame, shape, width, index) in zip(entries, expected):
        if (type(entry) is not dict or set(entry) !=
                {'kind', 'frame', 'offset', 'shape', 'encoding', 'bytes', 'sha256'} or
                (entry['kind'], entry['frame'], tuple(entry['shape']), entry['bytes']) !=
                (kind, frame, shape, width) or entry['offset'] != cursor or
                entry['encoding'] != 'float32-little-endian-C'):
            raise ValueError('exact target time and output layout')
        actual = unpack_output(output[cursor:cursor+width], entry)
        losses[index] = mse(actual, targets[index])
        cursor += width
    if cursor != len(output):
        raise ValueError('no unlisted trailing bytes')
    terminal = -Fraction.from_float(losses[0])/2
    terminal -= sum((Fraction.from_float(x)/8 for x in losses[1:]), Fraction())
    return dict(schema='hepta.paired-future-output-score.v1',
        score_rule_digest=digest(SCORE_SPEC), selected_plan_digest=digest(plan),
        future_identity=dict(future_pin), output_identity=dict(bytes=len(output),
            sha256=hashlib.sha256(output).hexdigest()),
        image_target_frame=4, video_target_frames=[4, 5, 6, 7],
        loss_bits=dict(image_mse=struct.pack('>d', losses[0]).hex(),
            video_frame_mse=[struct.pack('>d', x).hex() for x in losses[1:]]),
        terminal_before_any_integer_quantization=dict(numerator=str(terminal.numerator),
            denominator=str(terminal.denominator)),
        neural_calls=0, inverse_roots=0, owner_adoption_authority=False,
        owner_commit_must_be_checked_by_caller=True, future_loss_is_not_assumed_zero=True)
