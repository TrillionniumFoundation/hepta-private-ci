"""Streaming next-byte quality and confidence calibration in fixed coordinates."""
import math

import torch


def centered_label_contrast(smoothing=.1):
    return math.log(1-smoothing+smoothing/256)-math.log(smoothing/256)


def centered_mse(logits, labels, contrast):
    """Exact algebra for MSE against centered complete smoothed log labels."""
    scores = logits-logits.mean(dim=-1, keepdim=True)
    correct = scores.gather(-1, labels[..., None]).squeeze(-1)
    return (scores.square().sum(-1)-2*contrast*correct+contrast*contrast*(1-1/256)).mean()/256


class Metrics:
    def __init__(self, bins=15):
        self.bins = bins
        self.count = 0
        self.nll = self.correct = self.brier = self.mse = 0.
        self.bin_count = torch.zeros(bins, dtype=torch.float64)
        self.bin_confidence = torch.zeros_like(self.bin_count)
        self.bin_correct = torch.zeros_like(self.bin_count)

    @torch.no_grad()
    def add(self, logits, labels):
        logits = logits.reshape(-1, 256).double().cpu()
        labels = labels.reshape(-1).cpu()
        if not torch.isfinite(logits).all():
            raise FloatingPointError("nonfinite task logits")
        log_prob = logits.log_softmax(-1)
        prob = log_prob.exp()
        truth = prob.gather(-1, labels[:, None]).squeeze(-1)
        confidence, prediction = prob.max(-1)
        correct = prediction.eq(labels).double()
        self.count += len(labels)
        self.nll -= float(log_prob.gather(-1, labels[:, None]).sum())
        self.correct += float(correct.sum())
        self.brier += float((prob.square().sum(-1)-2*truth+1).sum())
        self.mse += len(labels)*float(centered_mse(logits, labels, centered_label_contrast()))
        slots = (confidence*self.bins).long().clamp_max(self.bins-1)
        self.bin_count += torch.bincount(slots, minlength=self.bins).double()
        self.bin_confidence += torch.bincount(slots, weights=confidence, minlength=self.bins)
        self.bin_correct += torch.bincount(slots, weights=correct, minlength=self.bins)

    def result(self):
        if self.count == 0 or int(self.bin_count.sum()) != self.count:
            raise ValueError("missing or inconsistent evaluation coverage")
        denominator = self.bin_count.clamp_min(1)
        conf = self.bin_confidence/denominator
        accuracy = self.bin_correct/denominator
        ece = float((self.bin_count*(accuracy-conf).abs()).sum())/self.count
        return dict(target_bytes=self.count, nll_nats_per_byte=self.nll/self.count,
            bits_per_byte=self.nll/self.count/math.log(2), accuracy=self.correct/self.count,
            multiclass_brier=self.brier/self.count, confidence_ece_15_bins=ece,
            centered_log_probability_mse=self.mse/self.count,
            confidence_bins=[dict(lower=i/self.bins, upper=(i+1)/self.bins,
                count=int(self.bin_count[i]), accuracy=float(accuracy[i]), mean_confidence=float(conf[i]))
                for i in range(self.bins)], state_reset="each nonoverlapping byte window")


@torch.no_grad()
def evaluate_cached(head, hidden, labels):
    metrics = Metrics()
    for start in range(0, len(labels), 2048):
        metrics.add(head(hidden[start:start+2048]), labels[start:start+2048])
    return metrics.result()
