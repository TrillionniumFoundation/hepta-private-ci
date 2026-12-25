"""Actual selected Torch path. No target, saved tree, or unselected refinement input."""
import time

import torch

from cost_trace import BUDGET, CostTrace, finite, hex64, need
from q_sampler import QSampler


def run_path(model, inputs, seed, input_id, arm, record, witness=None):
    """Caller has already loaded/verified STEP600 and applied the frozen arm edit."""
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    need(not record and arm in ("baseline", "edited"), "fresh_path_record")
    record.update(schema="hepta.selected-qplus-path.v1", seed=seed, input_id=input_id, arm=arm,
                  complete=False, decisions=[], terminal_tree_enumerated=False, target_received=False,
                  cost_scope="actual dense generator.linear and actor @ calls; not hardware instructions")
    finite(inputs, "inputs")
    need(tuple(inputs.shape) == (1, 128) and ((inputs >= 0) & (inputs <= 1)).all()
         and ((inputs[:, 64:] == 0) | (inputs[:, 64:] == 1)).all()
         and (inputs[:, :64][inputs[:, 64:] == 0] == 0).all(), "single_public_observation")
    need(not model.training and not any(p.requires_grad for p in model.parameters()), "frozen_eval_model")
    need(tuple(model.mean.shape) == tuple(model.scale.shape) == (96,)
         and (model.scale >= 1e-3).all(), "fixed_actor_coordinates")
    record["input_f64_le_hex"] = hex64(inputs)
    sampler, trace = QSampler(seed, input_id, record, witness), CostTrace(model, record)
    trace.install()
    try:
        with torch.inference_mode():
            h, text0, image0, _, p0, expanded_image = model.draft(inputs)
            need(trace.spent == 5792, "draft_actual_cost")
            token = sampler.draw(p0, "p0")
            text_logits, image_logits = text0[:, None, :], image0[:, None, :]
            probability, image = p0[:, None, :], expanded_image[:, :1, :].clone()
            used, route, stop = [False, False], "", None
            while not all(used):
                state = "actor" + route if route else "actor0"
                legal = (True, not used[0], not used[1])
                need(trace.spent + 288 <= BUDGET and all(not legal[a] or trace.spent + 288 + fee
                     + (288 if not used[2 - a] else 0) <= BUDGET
                     for a, fee in ((1, 3200), (2, 4928))), "full_legal_menu_reserved")
                tokens = torch.tensor([[token]], dtype=torch.int64)
                context = model.context(h, tokens, image)
                feature = model.features(context, probability, tokens, used, trace.spent)
                finite(feature, "features")
                need(tuple(feature.shape) == (1, 1, 96), "feature_layout")
                decision = dict(state=state, token=token, used=list(used), legal=list(legal),
                                spent_before=trace.spent, feature_f64_le_hex=hex64(feature),
                                image_before_f64_le_hex=hex64(image), returned=False)
                record["decisions"].append(decision)
                logits, actions = trace.actor(feature, state, legal)
                action = sampler.draw(actions, state)
                need(legal[action], "selected_legal_action")
                decision.update(action=action, spent_after=trace.spent, actor_macs=288,
                                logits_f64_le_hex=hex64(logits), probability_f64_le_hex=hex64(actions), returned=True)
                if action == 0:
                    stop = dict(token=token, image_f64_le_hex=hex64(image))
                    break
                if action == 1:
                    text_logits = text_logits + model.mlp("text_refiner", context)
                    probability = text_logits.softmax(-1)
                    token = sampler.draw(probability, "pit" if used[1] else "pt")
                    used[0], route = True, route + "T"
                else:
                    image_logits = image_logits + model.mlp("image_refiner", context)
                    image = image_logits.sigmoid()
                    used[1], route = True, route + "I"
            route = route or "STOP"
            final = image[0, 0].detach().contiguous().clone()
            finite(final, "terminal_image")
            need(tuple(final.shape) == (64,) and ((final >= 0) & (final <= 1)).all(), "complete_image")
            need(stop is None or stop == dict(token=token, image_f64_le_hex=hex64(final)), "stop_payload_identity")
            trace.close_path(route)
            sampler.finish(route)
            record.update(complete=True, token=token, route=route, image_f64_le_hex=hex64(final),
                          used=used, forced_stop=all(used), stop_payload=stop,
                          decision_count=len(record["decisions"]), node_count=len(record["draws"]))
            return record, final
    except BaseException as error:
        record.update(error_type=type(error).__name__, error=str(error), attempted_macs=trace.spent)
        raise
    finally:
        trace.restore()
        sampler.snapshot()
        record.update(wall_ns=time.perf_counter_ns() - started, cpu_ns=time.process_time_ns() - cpu,
                      observer_restored=True)
