"""Construct every fixed controlled history, including unselected action branches."""
from gamma_phase_model_v1.model import Model
from .capture import retained_call
from .admission import require_version
from .profile import CAP, DURATIONS, OBSERVATIONS, OUTCOMES, histories
from .words import state_record, summary_record


def build_tree(weights_path, work, trace):
    trace["histories"] = histories()
    trace["states"] = []
    trace["summaries"] = {}
    trace["model"] = None

    def keep_model(value):
        trace["model"] = value
        trace["model_weights_version_after"] = require_version(
            weights_path, trace["weights_read"]["version_before"])
        return dict(model_id=value.model_id, cap=value.cap)

    def construct():
        trace["model_weights_version_before"] = require_version(
            weights_path, trace["weights_read"]["version_before"])
        return Model(CAP, weights_path)

    model, _ = retained_call(work, trace, "model_construction", 500000, construct, keep_model)

    def keep_state(value, name, history, duration):
        record = state_record(value, name, history, duration)
        trace["states"].append(record)
        return record

    initial, _ = retained_call(work, trace, "initial", 500000, model.initial,
        lambda value: keep_state(value, "H000", (), None))
    all_histories = trace["histories"]
    lookup = {history: index for index, history in enumerate(all_histories)}
    live = {(): initial}
    for index, history in enumerate(all_histories):
        state = live[history]
        _, summary = retained_call(work, trace, "summarize", 100000,
            lambda state=state: model.summarize(state), summary_record)
        trace["summaries"][index] = summary
        if len(history) == 2:
            continue
        predicted = {}
        for duration in DURATIONS:
            name = "P%03d_%d" % (index, duration)
            value, _ = retained_call(work, trace, "predict_positive", 1000000,
                lambda state=state, duration=duration: model.predict(state, duration),
                lambda value, name=name, duration=duration:
                    keep_state(value, name, history, duration))
            predicted[duration] = value
        for sensor, duration in OBSERVATIONS:
            for outcome in OUTCOMES:
                child = history + ((sensor, duration, outcome),)
                child_index = lookup[child]
                value, _ = retained_call(work, trace, "observe_delta_zero", 100000,
                    lambda sensor=sensor, duration=duration, outcome=outcome:
                        model.observe(predicted[duration], 0, sensor, outcome),
                    lambda value, child=child, child_index=child_index:
                        keep_state(value, "H%03d" % child_index, child, None))
                live[child] = value
    work.take("tree_complete", 8192)
    if len(live) != 73 or len(trace["states"]) != 91 or len(trace["summaries"]) != 73:
        raise ArithmeticError("incomplete fixed history tree")
    work.check()
    return model, all_histories, lookup
