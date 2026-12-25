"""Confirm one original-mixture CVaR minimizer using directed Q128 envelopes."""
from fractions import Fraction as F
from exact_math import need
from directed_mixture import envelopes


def common_threshold(pmfs,case_ids):
    envelope=envelopes(pmfs,case_ids)
    scale=int(envelope['scale'])
    lower=F(envelope['lower_loss_measure']['tail_cutoff_loss_integer'],scale)
    upper=F(envelope['upper_loss_measure']['tail_cutoff_loss_integer'],scale)
    need(lower==upper,'global parent optimal eta unresolved; no midpoint substitution')
    return lower,envelope
