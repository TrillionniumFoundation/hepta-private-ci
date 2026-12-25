import torch

def protected_ridge(features, residual, protected):
    """FWSP O4 with exact preservation in the calibration reference span."""
    x = features.detach().to(dtype=torch.float64, device="cpu")
    r = residual.detach().to(dtype=torch.float64, device="cpu")
    p = protected.detach().to(dtype=torch.float64, device="cpu")
    if len(p):
        _, singular, directions = torch.linalg.svd(p, full_matrices=False)
        limit = torch.finfo(p.dtype).eps * max(p.shape) * singular.max()
        keep = directions[singular > limit]
        x = x - (x @ keep.T) @ keep
    ridge = .01 * features.detach().double().square().mean().item()
    ridge = max(ridge, torch.finfo(x.dtype).eps)
    gram = (x @ x.T) / len(x)
    gram.diagonal().add_(ridge)
    return x.T @ torch.linalg.solve(gram, r / len(x))
