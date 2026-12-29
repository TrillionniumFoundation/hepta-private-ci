"""Public copy-last anchor plus a zero-initialized learned residual.

This new profile explicitly retains public pixels; it is not the old state-only ABI.
Only pinned parent encoders/bodies and parameter layouts are used.
"""
from pathlib import Path
import sys

import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from video_models import HCSNVideo, MLPVideo, parameter_manifest

KINDS = ('residual_hcsn_state', 'residual_mlp')


class PublicResidual:
    def _declare_profile(self, kind):
        self.configuration = dict(self.configuration, kind=kind,
            residual_profile='hepta.public-copy-last-residual.v1',
            anchor='last observed RGB frame; fixed across all four horizons',
            decoder_input='actual parent latent produces residual; public anchor added explicitly',
            evolution=('same pinned HCSN stem consumes projected generated frames; no detach'
                if kind == 'residual_hcsn_state' else
                'same tanh MLP body advances latent; observed anchor retained separately'),
            output='clamp(anchor + raw residual, 0, 1) for loss, metrics and HCSN feedback',
            initialization='only existing final residual projection weight/bias set to zero',
            old_state_only_contract=False, future_target_input=False)

    def rollout(self, state, anchor, trace=False):
        if (anchor.ndim != 4 or list(anchor.shape[1:]) != [3,32,32]
                or anchor.dtype != torch.float32 or not torch.isfinite(anchor).all()
                or bool((anchor < 0).any()) or bool((anchor > 1).any())):
            raise ValueError('finite normalized public anchor required')
        predictions, trajectory, residuals = [], [], []
        for horizon in range(4):
            trajectory.append(state)
            residual = self.residual(state)
            if residual.shape != anchor.shape or not torch.isfinite(residual).all():
                raise ValueError('finite residual with public anchor shape required')
            frame = torch.clamp(anchor + residual, 0., 1.)
            predictions.append(frame)
            if trace:
                residuals.append(residual)
            if horizon < 3:
                state = self.advance(state, frame)
        return dict(prediction=torch.stack(predictions, dim=1), trajectory=trajectory,
            generated_frames=predictions if trace else None,
            raw_residuals=torch.stack(residuals, dim=1) if trace else None)

    def decode(self, state, anchor):
        residual = self.residual(state)
        if residual.shape != anchor.shape or not torch.isfinite(residual).all():
            raise ValueError('finite residual with public anchor shape required')
        return torch.clamp(anchor + residual, 0., 1.)

    def forward(self, context, trace=False):
        if (context.ndim != 5 or list(context.shape[1:]) != [4,3,32,32]
                or context.dtype != torch.float32):
            raise ValueError('four public float32 RGB context frames required')
        encoded = self.encode(context, trace)
        anchor = context[:, -1].clone()
        output = self.rollout(encoded['states'], anchor, trace)
        return dict(output, states=encoded['states'], encoded=encoded['encoded'], anchor=anchor)


class ResidualHCSNVideo(PublicResidual, HCSNVideo):
    def __init__(self, types):
        HCSNVideo.__init__(self, types)
        # No new random draws or parameters: retain the parent initialization.
        self.decoder[-1] = nn.Identity()
        with torch.no_grad():
            self.decoder[2].weight.zero_()
            self.decoder[2].bias.zero_()
        self._declare_profile('residual_hcsn_state')

    def residual(self, state):
        # Parent decode body now ends in Identity rather than Sigmoid.
        return HCSNVideo.decode(self, state)


class ResidualMLPVideo(PublicResidual, MLPVideo):
    def __init__(self):
        MLPVideo.__init__(self)
        with torch.no_grad():
            self.decoder.weight.zero_()
            self.decoder.bias.zero_()
        self._declare_profile('residual_mlp')

    def residual(self, state):
        if len(state) != 1 or state[0].ndim != 2 or state[0].shape[-1] != 14:
            raise ValueError('one actual parent MLP latent required')
        return self.decoder(state[0]).reshape(-1,3,32,32)

    def advance(self, state, predicted_frame):
        # Original MLP latent transition does not consume the generated frame.
        return [torch.tanh(self.body(state[0]))]


def make_model(kind, types):
    if kind == KINDS[0]:
        return ResidualHCSNVideo(types)
    if kind == KINDS[1]:
        return ResidualMLPVideo()
    raise ValueError('unknown frozen residual arm')


@torch.no_grad()
def predictions(model, context, batch=8):
    predicted, anchors, state_chunks = [], [], None
    for start in range(0, len(context), batch):
        output = model(context[start:start+batch])
        predicted.append(output['prediction']); anchors.append(output['anchor'])
        if state_chunks is None:
            state_chunks = [[] for _ in output['states']]
        for chunks, value in zip(state_chunks, output['states']):
            chunks.append(value)
    return torch.cat(predicted), [torch.cat(x) for x in state_chunks], torch.cat(anchors)


@torch.no_grad()
def from_carriers(model, states, anchor, batch=8):
    if len(anchor) != len(states[0]):
        raise ValueError('public carrier batch mismatch')
    return torch.cat([model.rollout([s[start:start+batch] for s in states],
        anchor[start:start+batch])['prediction'] for start in range(0,len(anchor),batch)])


def finite_gradient_receipt(receipt):
    """Zero upstream gradient at the first zero-head step is expected, not hidden."""
    return (not receipt['missing_or_nonfinite_active']
            and not receipt['inactive_with_gradient']
            and set(receipt['squared_l2_by_group']) ==
                {'input_encoder','output_decoder','recurrent_or_mlp_body'})


def mse_profile_choice(configuration, qualification):
    """External-MSE pilot choice, not a cost-aware/NDU deployment decision."""
    if configuration['selected_step'] == 0:
        return 'copy_last'
    if not qualification['functional_passed'] or not qualification['learned_path_qualified']:
        return 'copy_last'
    if not configuration['validation_mse'] < configuration['copy_validation_mse']:
        return 'copy_last'
    return configuration['kind']


def execute_mse_action(action, model, context):
    """COPY returns before any neural encode/forward. Its I/O/emit cost is not zero."""
    if action == 'copy_last':
        if (list(context.shape[1:]) != [4,3,32,32] or context.dtype != torch.float32
                or not torch.isfinite(context).all()
                or bool((context < 0).any()) or bool((context > 1).any())):
            raise ValueError('finite normalized public context required')
        return dict(prediction=context[:,-1:].expand(-1,4,-1,-1,-1),neural_executed=False)
    if action not in KINDS or model.configuration['kind'] != action:
        raise ValueError('frozen arm/action mismatch')
    return dict(model(context),neural_executed=True)
