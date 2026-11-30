"""Exact supervised_loss body from the original complete training source.

Only imports are narrowed to avoid unrelated native trading/runtime helpers.
"""
import torch
from torch.nn import functional as F
from original.integrity import ContractError
def supervised_loss(logits,labels,teachers=None,teacher_mask=None):
 if logits.ndim!=2 or logits.shape[1]!=7 or labels.shape!=logits.shape[:1]:raise ContractError('TYPED_LOSS_SHAPE')
 if not torch.isfinite(logits).all() or not ((labels>=0)&(labels<7)).all():raise ContractError('LOSS_INPUT_INVALID')
 primary=F.cross_entropy(logits,labels);auxiliary=logits.sum()*0
 if teachers is not None:
  if teachers.shape!=logits.shape or teacher_mask is None or teacher_mask.shape!=labels.shape:raise ContractError('TEACHER_ALIGNMENT')
  active=teachers[teacher_mask]
  if active.numel():
   if not torch.isfinite(active).all() or (active<0).any() or not torch.allclose(active.sum(-1),torch.ones_like(active[:,0]),atol=1e-6):raise ContractError('TEACHER_PROBABILITIES_INVALID')
   auxiliary=-(active*F.log_softmax(logits[teacher_mask],-1)).sum(-1).mean()
 return primary+.1*auxiliary
