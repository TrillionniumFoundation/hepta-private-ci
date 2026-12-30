"""Exact finite constraint compiler for an independently stored sparse output head."""
from fractions import Fraction

F = Fraction


def dot(a, b):
    if len(a) != len(b):
        raise ValueError('dimension mismatch')
    return sum((F(x)*F(y) for x, y in zip(a, b)), F(0))


def compile_constraints(hidden, original_logits, targets, edited_tokens, margin):
    """Return A,b for A vec(delta_W_E)>=b, with vocabulary outside E unchanged."""
    if not hidden or len(hidden) != len(original_logits) or len(hidden) != len(targets):
        raise ValueError('matching nonempty observations required')
    width, vocab = len(hidden[0]), len(original_logits[0])
    edited = list(edited_tokens)
    if width < 1 or vocab < 2 or not edited or edited != sorted(set(edited)):
        raise ValueError('positive dimensions and sorted unique edited token IDs required')
    if any(type(x) is not int or x < 0 or x >= vocab for x in edited):
        raise ValueError('invalid edited token ID')
    if F(margin) <= 0:
        raise ValueError('positive strict margin required')
    positions = {token: j for j, token in enumerate(edited)}
    outside = [j for j in range(vocab) if j not in positions]
    rows, rhs, labels = [], [], []
    for i, (h, logits, target) in enumerate(zip(hidden, original_logits, targets)):
        if len(h) != width or len(logits) != vocab or type(target) is not int or target not in positions:
            raise ValueError('inconsistent row shape or unedited target')
        h, logits = [F(x) for x in h], [F(x) for x in logits]
        if outside:
            competitor = max(outside, key=lambda j: (logits[j], -j))
            row = [F(0)]*(len(edited)*width)
            start = positions[target]*width
            row[start:start+width] = h
            rows.append(row)
            rhs.append(F(margin)+logits[competitor]-logits[target])
            labels.append({'observation': i, 'type': 'unchanged_maximum', 'token': competitor})
        for other in edited:
            if other == target:
                continue
            row = [F(0)]*(len(edited)*width)
            start = positions[target]*width
            row[start:start+width] = h
            start = positions[other]*width
            row[start:start+width] = [-x for x in h]
            rows.append(row)
            rhs.append(F(margin)+logits[other]-logits[target])
            labels.append({'observation': i, 'type': 'edited_competitor', 'token': other})
    return {'matrix': rows, 'rhs': rhs, 'labels': labels, 'edited_tokens': edited,
            'width': width, 'vocabulary': vocab, 'observations': len(hidden),
            'constraints_per_observation': len(edited)-(not outside)}


def compressed_slacks(compiled, updates):
    if len(updates) != len(compiled['edited_tokens']) or any(len(v) != compiled['width'] for v in updates):
        raise ValueError('sparse update shape mismatch')
    flat = [F(x) for row in updates for x in row]
    return [dot(row, flat)-b for row, b in zip(compiled['matrix'], compiled['rhs'])]


def full_vocabulary_slacks(hidden, logits, targets, edited_tokens, updates, margin):
    if not hidden or len(hidden) != len(logits) or len(hidden) != len(targets):
        raise ValueError('matching nonempty observations required')
    width, vocab = len(hidden[0]), len(logits[0])
    if width < 1 or vocab < 2 or F(margin) <= 0:
        raise ValueError('positive dimensions and strict margin required')
    if not edited_tokens or list(edited_tokens) != sorted(set(edited_tokens)):
        raise ValueError('sorted distinct token-to-physical-row assignment required')
    if any(type(v) is not int or v < 0 or v >= vocab for v in edited_tokens):
        raise ValueError('invalid edited token ID')
    if len(edited_tokens) != len(updates) or any(len(row) != width for row in updates):
        raise ValueError('sparse update shape mismatch')
    if any(len(row) != width for row in hidden) or any(len(row) != vocab for row in logits):
        raise ValueError('inconsistent observation shape')
    if any(type(t) is not int or t not in edited_tokens for t in targets):
        raise ValueError('uncovered target')
    index = dict(zip(edited_tokens, updates))
    result = []
    for h, original, target in zip(hidden, logits, targets):
        actual = [F(value)+(dot(h, index[j]) if j in index else F(0))
                  for j, value in enumerate(original)]
        result.append([actual[target]-value-F(margin)
                       for j, value in enumerate(actual) if j != target])
    return result


def summary_array_bytes(observations, width, edited_count, vocab, scalar_bytes=4):
    if min(observations, width, edited_count, vocab, scalar_bytes) < 1 or edited_count >= vocab:
        raise ValueError('requires nonempty unchanged vocabulary')
    return {'full_logit_array_bytes': observations*vocab*scalar_bytes,
            'hidden_array_bytes': observations*width*scalar_bytes,
            'selected_original_logits_bytes': observations*edited_count*scalar_bytes,
            'outside_maximum_bytes': observations*scalar_bytes,
            'target_int32_bytes': observations*4,
            'summary_array_bytes': observations*(width+edited_count+1)*scalar_bytes+observations*4,
            'physical_sparse_update_bytes': edited_count*width*scalar_bytes,
            'full_head_bytes': vocab*width*scalar_bytes,
            'metadata_basis_projection_capture_and_transport_overhead_included': False}
