"""Exactly three fixed eight-step paths; no model, fitting, or downloads."""
import numpy as np


def drive(prompt, solution, call, record):
    prompt = np.asarray(prompt, dtype='<i8')
    solution = np.asarray(solution, dtype='<i8')
    if prompt.shape != (64,) or solution.shape != (8,) or np.any(prompt < 0) or np.any(solution < 0):
        raise ValueError('fixed prompt64/solution8 contract')
    outputs = {}
    for phase in ('teacher_forced', 'parent_greedy', 'candidate_greedy'):
        selected = []
        for step in range(8):
            prior = solution[:step] if phase == 'teacher_forced' else np.asarray(selected, dtype='<i8')
            prefix = np.concatenate((prompt, prior))
            expected_prefix = np.concatenate((prompt, solution[:step]))
            observation = call(phase, step, prefix, phase != 'parent_greedy')
            chosen = int(observation['chosen_token'])
            if chosen < 0:
                raise ValueError('nonnegative selected token')
            selected.append(chosen)
            record(phase, step, prefix, bool(np.array_equal(prefix, expected_prefix)), observation)
        outputs[phase] = selected
    return outputs


def matching_prefix(actual, desired):
    count = 0
    for a, b in zip(actual, desired):
        if int(a) != int(b):
            break
        count += 1
    return count
