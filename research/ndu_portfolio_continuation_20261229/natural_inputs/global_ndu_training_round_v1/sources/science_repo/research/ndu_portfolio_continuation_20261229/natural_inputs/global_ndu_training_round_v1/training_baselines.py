"""Actual train-fitted non-neural references, with all original negative comparisons kept."""
import torch
from training_models import terminal
from training_law import value, content_summary


def baselines(datasets, trace, evidence):
    evidence.guard()
    train = datasets["train"]
    image_mean = train["image"]["source"].mean(0)
    speech = train["speech"]["source"]
    mask = torch.arange(4096)[None, :] < train["speech"]["lengths"][:, None]
    counts = mask.sum(0)
    speech_mean = torch.where(counts > 0, (speech * mask).sum(0) / counts.clamp_min(1), 0.)
    report = dict(training_samples_per_modality=64, fitted_from_split="train",
                  neural_calls=0, dataset_cpu_work_in_host_time=True, rows=[])
    for split, data in datasets.items():
        for name, waveform in (("mean_image_silence", torch.zeros_like(speech_mean)),
                               ("mean_image_mean_speech", speech_mean)):
            evidence.guard()
            ys, errors = [], {}
            for kind, prediction in (("image", image_mean.expand(64, 28, 28)),
                                     ("speech", waveform.expand(64, 4096))):
                y, loss = terminal(kind, prediction, data[kind]["target"], data[kind]["lengths"])
                ys.append(y.detach())
                errors[kind] = loss.detach()
            y = torch.cat(ys)
            _, utility = value(y, .1, trace, evidence, "baseline." + name + "." + split)
            report["rows"].append(dict(name=name, split=split, common_ndu_objective=utility,
                                       content=content_summary(y, errors)))
    copy_y = torch.full((128,), -.25, dtype=torch.float64)
    _, utility = value(copy_y, .1, trace, evidence, "baseline.target_copy_upper_bound")
    report["target_copy_upper_bound"] = dict(common_ndu_objective=utility,
        per_example_mse=0., neural_calls=0,
        meaning="Identity reconstruction without a bottleneck; not a learned-model result.",
        constant_distribution_scalar_reused_across_splits=True)
    evidence.document("BASELINES.json", report)
    return report
