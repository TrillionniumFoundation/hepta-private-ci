"""Full finite-law first pass and exact frozen-cotangent replay."""
import torch
from training_models import KINDS, Fence, parameters, terminal
from training_data import flat_tensors, keys
from training_cotangents import chunk_surrogate, verify_partition
from training_law import content_summary


def forward_dataset(predictors, dataset, split, meter, evidence, label,
                    fence=None, retain_predictions=False):
    evidence.guard()
    if fence is None:
        fence = Fence(predictors, flat_tensors(dataset), label)
    ys, losses, predictions = [], {}, {}
    for kind in KINDS:
        own_y, own_losses, own_predictions = [], [], []
        item = dataset[kind]
        for start in range(0, 64, 8):
            evidence.guard()
            fence.check()
            lengths = None if item["lengths"] is None else item["lengths"][start:start + 8]
            with torch.no_grad():
                output = meter.predict(kind, item["source"][start:start + 8], lengths,
                    fence.generation, label + "." + kind + "." + str(start))
                y, loss = terminal(kind, output, item["target"][start:start + 8], lengths)
                own_y.append(y.detach().clone())
                own_losses.append(loss.detach().clone())
                if retain_predictions:
                    own_predictions.append(output.detach().clone())
            fence.check()
            del output, y, loss, lengths
        ys.append(torch.cat(own_y))
        losses[kind] = torch.cat(own_losses)
        if retain_predictions:
            predictions[kind] = torch.cat(own_predictions)
    fence.check(content=True)
    y = torch.cat(ys)
    evidence.emit("full_distribution.forward_complete", dict(label=label, split=split,
        generation=fence.generation, atoms=128, chunks=16, **content_summary(y, losses)))
    return dict(y=y, losses=losses, predictions=predictions,
                generation=fence.generation, fence=fence)


def replay_gradient(predictors, dataset, split, frozen_law, fence, meter, budget, evidence, label):
    evidence.guard()
    active = parameters(predictors, active_only=True)
    total = {name: torch.zeros_like(p) for name, p in active.items()}
    descriptors, gradients_by_chunk = [], []
    all_keys = keys(split, dataset)
    if all_keys != frozen_law.keys or fence.generation != frozen_law.generation:
        raise ValueError("same global law, sample order and parameter generation")
    for kind_index, kind in enumerate(KINDS):
        names = list(predictors[kind].parameters(active_only=True))
        tensors = [active[name] for name in names]
        item = dataset[kind]
        for start in range(0, 64, 8):
            evidence.guard()
            fence.check()
            lengths = None if item["lengths"] is None else item["lengths"][start:start + 8]
            output = meter.predict(kind, item["source"][start:start + 8], lengths,
                fence.generation, label + "." + kind + "." + str(start))
            y, errors = terminal(kind, output, item["target"][start:start + 8], lengths)
            offset = kind_index * 64 + start
            loss, descriptor = chunk_surrogate(frozen_law, offset, y,
                keys=all_keys[offset:offset + 8], generation=fence.generation)
            evidence.guard()
            budget.add("model_backward_attempts", 1)
            evidence.emit("model_backward.begin", dict(label=label, kind=kind,
                start=start, generation=fence.generation, coverage=descriptor))
            try:
                gradients = torch.autograd.grad(loss, tensors, allow_unused=False)
                budget.add("model_backward_completed", 1)
            except BaseException as error:
                try:
                    evidence.emit("model_backward.failed", dict(label=label, kind=kind, start=start,
                        error_type=type(error).__name__, error=str(error)[:1024],
                        partial_backward_work_not_assumed_zero=True), allow_late=True)
                except BaseException as retention_error:
                    evidence.record_retention_failure("model_backward.failed", retention_error)
                raise
            if (len(gradients) != len(names)
                    or any(g is None or not bool(torch.isfinite(g).all()) for g in gradients)):
                raise ArithmeticError("missing/nonfinite real replay gradient")
            norm2 = sum(float(g.detach().square().sum()) for g in gradients)
            for name, gradient in zip(names, gradients):
                total[name].add_(gradient.detach())
            row = dict(kind=kind, start=start, stop=start + 8,
                       parameter_tensors=len(names), gradient_squared_l2=norm2,
                       generation=fence.generation, coverage=descriptor,
                       actual_model_backward_completed=True)
            gradients_by_chunk.append(row)
            descriptors.append(descriptor)
            evidence.emit("model_backward.finish", row, allow_late=True)
            fence.check()
            del output, y, errors, loss, gradients, lengths
    fence.check(content=True)
    coverage = verify_partition(frozen_law, descriptors)
    if len(gradients_by_chunk) != 16 or any(not bool(torch.isfinite(g).all()) for g in total.values()):
        raise ArithmeticError("complete finite real global gradient")
    evidence.emit("global_gradient.complete", dict(label=label, generation=fence.generation,
        coverage=coverage, actual_model_backwards=16, active_tensors=len(total),
        scalar_law_digest=frozen_law.content_digest))
    return total
