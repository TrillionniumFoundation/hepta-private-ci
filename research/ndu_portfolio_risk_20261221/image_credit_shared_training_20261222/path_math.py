"""Live probability, public-state and executed-work primitives for selected paths."""
import torch

BASE, TEXT, IMAGE, ACTOR, BUDGET, FEE = 5792, 3200, 4928, 288, 18000, 5e-6
ROUTES = ('STOP', 'T', 'TI', 'I', 'IT')
ROUTE_COSTS = (6080, 9568, 14496, 11296, 14496)
LAYERS = {'encoder.0': (128, 32), 'encoder.2': (32, 16), 'text_head': (16, 10),
          'image_head': (16, 64), 'text_refiner.0': (90, 32), 'text_refiner.2': (32, 10),
          'image_refiner.0': (90, 32), 'image_refiner.2': (32, 64)}


class PathFailure(ValueError):
    def __init__(self, message, **evidence):
        super().__init__(message)
        self.evidence = {k: v.detach().cpu().clone() if isinstance(v, torch.Tensor) else v
                         for k, v in evidence.items()}


def require(condition, message, **evidence):
    if not bool(condition):
        raise PathFailure(message, **evidence)


def finite(value, name):
    require(value.dtype == torch.float64 and value.device.type == 'cpu'
            and torch.isfinite(value).all(), 'Nonfinite/non-F64 CPU tensor: ' + name, value=value)


def distribution(logits, legal, name):
    """Canonical p=exp(log_softmax); no floors or silently dropped legal actions."""
    finite(logits, name)
    require(logits.ndim == 2 and legal.dtype == torch.bool and legal.device == logits.device
            and legal.shape == logits.shape and legal.any(-1).all(), 'Invalid categorical mask', legal=legal)
    logp = logits.masked_fill(~legal, -torch.inf).log_softmax(-1)
    p = logp.exp()
    require(torch.isfinite(logp[legal]).all() and torch.isfinite(p).all()
            and (p[legal] > 0).all() and (p[legal] <= 1).all()
            and (p[~legal] == 0).all() and torch.isneginf(logp[~legal]).all()
            and ((p.sum(-1)-1).abs() <= 2e-13).all(),
            'Invalid probability or legal softmax underflow: ' + name, logits=logits, legal=legal, logp=logp, p=p)
    return logp, p


def choose(logp, p, generator, forced=None):
    if forced is None:
        require(isinstance(generator, torch.Generator) and generator.device.type == 'cpu', 'CPU Generator required')
        index = torch.multinomial(p.detach(), 1, replacement=True, generator=generator).squeeze(-1)
    else:
        require(forced.dtype == torch.int64 and forced.device == p.device and forced.shape == (len(p),)
                and ((forced >= 0) & (forced < p.shape[1])).all(), 'Invalid forced index', forced=forced)
        index = forced
    selected = p.gather(-1, index[:, None]).squeeze(-1)
    score_logp = logp.gather(-1, index[:, None]).squeeze(-1)
    require((selected > 0).all() and torch.isfinite(score_logp).all(), 'Selected impossible action', index=index, p=p)
    return index, score_logp


class Work:
    """Counts returned Linear calls, not inferred path costs or backward FLOPs."""
    def __init__(self, model):
        self.model, self.calls, self.attempts = model, [], []

    def linear(self, name, value):
        width, height = LAYERS[name]
        finite(value, name + '/input')
        weight = self.model.theta[(name + '.weight').replace('.', '__')]
        require(value.ndim == 2 and value.shape[1] == width and weight.shape == (height, width), 'Linear shape mismatch')
        entry = dict(layer=name, rows=len(value), input_width=width, output_width=height,
                     macs=len(value)*width*height, scope='actual_training_forward')
        self.attempts.append(entry)
        output = self.model.linear(name, value)
        require(output.shape == (len(value), height), 'Returned Linear shape mismatch')
        self.calls.append(entry)
        finite(output, name + '/output')
        return output

    def mlp(self, name, value):
        return self.linear(name + '.2', self.linear(name + '.0', value).tanh())

    def actor(self, feature):
        finite(feature, 'actor/features')
        m = self.model
        require(feature.shape[1:] == (96,) and m.alpha.shape == (96, 3) and m.beta.shape == (3,), 'Actor shape mismatch')
        finite(m.mean, 'fixed mean')
        finite(m.scale, 'fixed scale')
        require(m.mean.shape == m.scale.shape == (96,) and not m.mean.requires_grad
                and not m.scale.requires_grad and (m.scale >= 1e-3).all(), 'Fixed coordinate contract')
        entry = dict(layer='linear_actor', rows=len(feature), input_width=96, output_width=3,
                     macs=len(feature)*ACTOR, scope='actual_training_forward')
        self.attempts.append(entry)
        output = ((feature-m.mean)/m.scale) @ m.alpha + m.beta
        self.calls.append(entry)
        finite(output, 'actor/logits')
        return output

    @property
    def macs(self):
        return sum(row['macs'] for row in self.calls)


def context(h, token, image):
    return torch.cat((h, torch.nn.functional.one_hot(token, 10).to(h.dtype), image), -1)


def features(ctx, probabilities, token, used, spent):
    selected = probabilities.gather(-1, token[:, None])
    ordered = probabilities.sort(-1).values
    flags = torch.cat((used.to(ctx.dtype), ((BUDGET-spent).to(ctx.dtype)/BUDGET)[:, None]), -1)
    return torch.cat((ctx, flags, selected, ordered[:, -1:], (ordered[:, -1]-ordered[:, -2])[:, None]), -1)


def legal_actions(used, spent):
    require((spent+ACTOR <= BUDGET).all() and not used.all(-1).any(), 'No funded actor decision', spent=spent, used=used)
    legal = torch.stack((torch.ones_like(used[:, 0]),
        ~used[:, 0] & (spent+ACTOR+TEXT+(~used[:, 1]).to(spent.dtype)*ACTOR <= BUDGET),
        ~used[:, 1] & (spent+ACTOR+IMAGE+(~used[:, 0]).to(spent.dtype)*ACTOR <= BUDGET)), -1)
    require(torch.equal(legal[:, 1:], ~used), 'Fixed full menu changed', legal=legal, used=used, spent=spent)
    return legal


def score(path, target, label):
    """Targets enter only after the target-blind path has terminated."""
    image, token = path['image'], path['token']
    finite(image, 'terminal image for scoring')
    finite(target, 'training target')
    require(image.ndim == 2 and image.shape[1] == 64 and ((image >= 0) & (image <= 1)).all()
            and target.shape == image.shape and ((target >= 0) & (target <= 1)).all()
            and label.dtype == torch.int64 and label.device == image.device and label.shape == token.shape
            and ((label >= 0) & (label < 10)).all(), 'Invalid terminal targets')
    weight = 1 + 3*target
    error = (weight*(image-target).square()).sum(-1)/weight.sum(-1)
    quality = (token == label).to(image.dtype)*(1-error)
    value = quality-FEE*path['inference_macs'].to(image.dtype)
    finite(value, 'terminal value')
    return dict(value=value, quality=quality, foreground_mse=error)
