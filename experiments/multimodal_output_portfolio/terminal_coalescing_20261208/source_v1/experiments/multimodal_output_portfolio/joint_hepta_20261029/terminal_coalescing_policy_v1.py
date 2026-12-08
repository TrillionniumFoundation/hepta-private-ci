"""Terminal VERIFY coalescing with an explicit latent-action coupling.

The deployed draw uses the original categorical law and original owned RNG,
then maps a dominated VERIFY to STOP. The effective STOP score is the log of
the summed mass. The original latent score is also a valid augmented-sample
score when the latent action is retained and the payoff is mapped accordingly.
Neither score permits substituting the original STOP score for a merged STOP.

This module does not supply a complete training replay or a physical-cost
gradient. Its predictable Boolean gate is evaluated before the action draw.
"""

from dataclasses import dataclass

import torch

from .budget_v3 import ACTIONS


VERIFY = ACTIONS.index("verify")
STOP = ACTIONS.index("stop")


def dominated(*, remaining, steps, horizon, fresh, stopped=False):
    """Sufficient gate for the frozen 30-credit VERIFY / 55-credit reserve law."""
    if (
        type(remaining) is not int
        or remaining < 0
        or type(steps) is not int
        or steps < 0
        or type(horizon) is not int
        or not 0 <= horizon <= 64
        or type(fresh) is not bool
        or type(stopped) is not bool
    ):
        raise ValueError(
            "Explicit finite integer credits/clocks and Boolean state flags required"
        )
    if stopped or fresh or steps >= horizon or remaining < 85:
        return False
    return steps + 1 >= horizon or remaining - 30 < 80


@dataclass(frozen=True)
class TerminalPolicyLaw:
    latent_log_probabilities: torch.Tensor
    effective_log_probabilities: torch.Tensor
    latent_legal_mask: torch.Tensor
    effective_legal_mask: torch.Tensor
    coalesced: bool


@dataclass(frozen=True)
class TerminalPolicyChoice:
    latent_index: int
    effective_index: int
    stochastic: bool


def policy_laws(logits, legal_mask, *, coalesce):
    """Return original and pushed-forward log laws, preserving live derivatives."""
    if (
        not torch.is_tensor(logits)
        or logits.shape != (1, len(ACTIONS))
        or logits.dtype != torch.float64
        or logits.device.type != "cpu"
        or not torch.is_tensor(legal_mask)
        or legal_mask.shape != logits.shape
        or legal_mask.dtype != torch.bool
        or legal_mask.device != logits.device
        or type(coalesce) is not bool
        or not bool(legal_mask[0, STOP])
    ):
        raise ValueError(
            "One CPU float64 policy row and a legal reserved STOP are required"
        )
    if coalesce and not bool(legal_mask[0, VERIFY]):
        raise ValueError("A terminal VERIFY can only be coalesced while it is legal")
    latent = logits.masked_fill(~legal_mask, -torch.inf).log_softmax(-1)
    if not bool(torch.isfinite(latent[legal_mask]).all()):
        raise ValueError("Nonfinite feasible original action law")
    if coalesce:
        stop = torch.logsumexp(latent[:, VERIFY : STOP + 1], dim=-1, keepdim=True)
        effective = torch.cat(
            (latent[:, :VERIFY], torch.full_like(stop, -torch.inf), stop), dim=-1
        )
        effective_mask = legal_mask.clone()
        effective_mask[:, VERIFY] = False
    else:
        effective = latent
        effective_mask = legal_mask
    return TerminalPolicyLaw(latent, effective, legal_mask, effective_mask, coalesce)


def map_latent_action(index, *, coalesce):
    if (
        type(index) is not int
        or not 0 <= index < len(ACTIONS)
        or type(coalesce) is not bool
    ):
        raise ValueError(
            "An explicit original action index and Boolean gate are required"
        )
    return STOP if coalesce and index == VERIFY else index


def choose(law, *, strategy, generator):
    """Sample old then map; greedy maps the old argmax without re-ranking."""
    if type(law) is not TerminalPolicyLaw or strategy not in {"dynamic", "greedy"}:
        raise ValueError(
            "Only declared dynamic or mapped-old-argmax selection is supported"
        )
    if strategy == "dynamic":
        if not isinstance(generator, torch.Generator) or generator.device.type != "cpu":
            raise ValueError("An owned CPU policy generator is required")
        latent = int(
            torch.multinomial(
                law.latent_log_probabilities.exp(), 1, generator=generator
            ).item()
        )
    else:
        latent = int(law.latent_log_probabilities.argmax(-1).item())
    effective = map_latent_action(latent, coalesce=law.coalesced)
    if not bool(law.latent_legal_mask[0, latent]) or not bool(
        law.effective_legal_mask[0, effective]
    ):
        raise ValueError("Policy selected an action outside its declared support")
    return TerminalPolicyChoice(latent, effective, strategy == "dynamic")


def action_log_probability(law, index, *, representation):
    """Select the score matching either retained latent or effective actions.

    Effective STOP uses logsumexp(original VERIFY, original STOP). With a
    retained latent action, its original log probability instead describes the
    augmented latent experiment. Do not mix a marginalized sample description
    with a fabricated latent action or the unmerged original STOP score.
    """
    if (
        type(law) is not TerminalPolicyLaw
        or type(index) is not int
        or not 0 <= index < len(ACTIONS)
    ):
        raise ValueError("Explicit law and valid action index required")
    if representation == "latent":
        values, mask = law.latent_log_probabilities, law.latent_legal_mask
    elif representation == "effective":
        values, mask = law.effective_log_probabilities, law.effective_legal_mask
    else:
        raise ValueError("Score representation must be latent or effective")
    if not bool(mask[0, index]):
        raise ValueError("The requested score has no mass in this representation")
    return values[0, index]
