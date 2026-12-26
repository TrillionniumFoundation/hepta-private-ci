"""Three fixed reference fits and same-law finite teacher; no external effects."""
from english_pair_math import (ACTIONS, HISTORIES, Q24, Q32, add, canonical, controls,
    count, f64words, greater, head, legal, mean, need, neg, nominal_budget, pin,
    quantize, r, real, rnd, sub, terminal_utility)


def visible(row, history):
    return tuple(row["sides"][side]["full" if side in history else "prefix"]
                 for side in (0, 1))


def teacher(rows, labels, task_scores, preference_states, trace):
    """Condition across all fixed root atoms; no hidden family/case conditioning."""
    need(len(rows) == 64 and set(labels) == {row["episode_id"] for row in rows},
         "fixed fit teacher support")
    groups = {}
    for history in HISTORIES:
        for row in rows:
            episode = row["episode_id"]
            p = [0, 0] if preference_states is None else preference_states[episode][str(history)]
            # Exact budget, paid state and logical clock are shared within a
            # declared history, included explicitly in the conditioning key.
            boundary = {"history": history, "P": p, "budget": nominal_budget(history),
                        "logical_ticks": len(history), "paid_mask": [0, 0]}
            key = (visible(row, history), canonical(boundary))
            groups.setdefault((history, key), []).append(episode)
    by_case = {}
    for (history, key), atoms in groups.items():
        for episode in atoms:
