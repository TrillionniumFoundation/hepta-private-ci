"""A declared differentiable decoder/feedback surrogate, without codec STE."""
from dataclasses import dataclass
import torch
from memory_codec import ASCII, Memory


@dataclass(frozen=True)
class SoftPayload:
    mode: int
    values: torch.Tensor
    probabilities: torch.Tensor
    memory: Memory
    feedback: torch.Tensor


def decode(memory, head):
    """Input-only composition; head gradients at copied positions are zero."""
    hidden = torch.tensor(memory.missing, dtype=torch.int64)
    observed = torch.tensor(memory.values, dtype=torch.float64)
    if memory.mode == 0:
        probabilities = torch.softmax(head[hidden, 33:127].to(torch.float64), dim=-1)
        generated = probabilities @ torch.tensor(ASCII, dtype=torch.float64)
    else:
        probabilities = torch.empty((0, 0), dtype=torch.float64)
        values = head.to(torch.float64)
        generated = (32767*values if memory.mode == 2 else 127.5*(values+1))[hidden]
    values = observed.scatter(0, hidden, generated)
    normalized = values/32768 if memory.mode == 2 else values/127.5-1
    means = []
    for k in range(15):
        part = normalized[len(values)*k//15:len(values)*(k+1)//15]
        means.append(part.mean() if len(part) else head.sum().to(torch.float64)*0)
    feedback = torch.stack(means + [torch.ones((), dtype=torch.float64)])
    if not bool(torch.isfinite(values).all()) or not bool(torch.isfinite(feedback).all()):
        raise ValueError("Finite soft composition and feedback required")
    return SoftPayload(memory.mode, values, probabilities, memory, feedback)


def quality(payload, target):
    """Reward-only target access, after target-free generation is complete.

Numeric quality uses original units/spans without quantization. Text is expected
aligned byte agreement, a proxy for actual UTF-8 byte edit quality, not its exact
expectation. Hidden non-ASCII target characters can be outside the finite head.
"""
    if not target[0]:
        raise ValueError("Valid reward target required")
    expected = target[1]
    if payload.mode:
        if len(expected) != len(payload.values):
            raise ValueError("Fixed numeric reward extent")
        target_values = torch.tensor(expected, dtype=torch.float64)
        span = 65535 if payload.mode == 2 else 255
        return 1-((payload.values-target_values)/span).square().mean()
    hidden = {offset: j for j, offset in enumerate(payload.memory.missing)}
    result = payload.values.sum()*0
    for offset in range(min(len(payload.values), len(expected))):
        byte = expected[offset]
        if offset in hidden:
            if byte in ASCII:
                result = result + payload.probabilities[hidden[offset], byte-33]
        else:
            result = result + int(payload.memory.values[offset] == byte)
    denominator = max(len(payload.values), len(expected))
    return result/denominator if denominator else result+1
