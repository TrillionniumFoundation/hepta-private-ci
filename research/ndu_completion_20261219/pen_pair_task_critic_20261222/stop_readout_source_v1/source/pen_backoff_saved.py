"""Saved-only fixed conditional backoff; no fit, model, native, exp or log call.
Uses the original Reader callback and create-only freeze callbacks. No new Owner.
"""
from fractions import Fraction
import numpy as np
import pen_pair_critic as critic
from pen_pair_verify import Teacher, Test
from pen_constrained_backoff import (BASELINE, canonical, pin, exact, family,
    decode_scores, choose, gate, select_calibration, admit_test_phase, need)
from pen_backoff_saved_inputs import SavedInputs, metadata, saved_rows

def _errors(classes, labels, choices):
    n=len(choices)
    need(len(classes)==len(labels)==n and all(type(a) is int and 0<=a<3 for a in choices),
         "fixed_menu_choices_and_truth_shape")
    return [[int(int(classes[i,a,j])!=int(labels[i][j])) for j in range(2)]
            for i,a in enumerate(choices)]

def _freeze(callback, value, cap, work, kind, checkpoint):
    raw=canonical(value)
    need(len(raw)<=cap and work[kind+"_freeze_attempts"]==0, "bounded_one_freeze:"+kind)
    checkpoint();work[kind+"_freeze_attempts"]+=1
    observed=callback(raw)
    need(observed==pin(raw), "whole_create_only_freeze_readback:"+kind)
    work[kind+"_freeze_returns"]+=1
    checkpoint()
    return observed

