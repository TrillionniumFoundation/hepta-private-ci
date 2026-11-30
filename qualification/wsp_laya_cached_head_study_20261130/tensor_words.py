"""Exact logical CPU tensor words, including dtype, shape and signed zero."""
import torch

def same_bits(left,right):
    if not isinstance(left,torch.Tensor) or not isinstance(right,torch.Tensor):
        raise TypeError("tensor bit comparison")
    if left.shape!=right.shape or left.dtype!=right.dtype:
        return False
    for value in (left,right):
        if value.device.type!="cpu" or value.layout!=torch.strided or value.is_conj() or value.is_neg():
            raise ValueError("ordinary dense CPU tensor required for word comparison")
    # reshape first also supports the scalar Adam step tensor.
    a=left.detach().contiguous().reshape(-1).view(torch.uint8)
    b=right.detach().contiguous().reshape(-1).view(torch.uint8)
    return torch.equal(a,b)
