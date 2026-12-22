"""One fixed 72-input arm; no model/label import at module import time."""
from pathlib import Path
import hashlib
import math
import struct
import sys

INPUTS = ('input_ids', 'attention_mask', 'marker_pos', 'marker_mask', 'qtype')
NAMES = ('scorer1_input', 'scorer3_input', 'act_input', 'act2_input', 'price_logits',
         'action_logits', 'raw_price_probs', 'encoder_cls_and_markers', 'pre_layernorm_markers')
SHAPES = {'scorer1_input': [1, 7, 768], 'scorer3_input': [1, 7, 768],
          'act_input': [1, 772], 'act2_input': [1, 256], 'price_logits': [1, 7],
          'action_logits': [1, 2], 'raw_price_probs': [1, 7],
          'encoder_cls_and_markers': [1, 8, 768], 'pre_layernorm_markers': [1, 7, 768]}
COUNT_KEYS = ('call_intents', 'full_model_started', 'full_model_returned', 'observers_completed',
              'derived_raw_softmax_started', 'derived_raw_softmax_returned', 'encoder_hook_returns',
              'input_rows_validated', 'final_frozen_base_check_started', 'final_frozen_base_check_returned')

def need(value, reason):
    if not value: raise ValueError(reason)

def read_saved(root, descriptor):
    from cloud_support import read_bound
    need(Path(descriptor['name']).name == descriptor['name'], 'FIXED_INPUT_BASENAME')
    return read_bound(Path(root) / descriptor['name'], descriptor, 65536)

