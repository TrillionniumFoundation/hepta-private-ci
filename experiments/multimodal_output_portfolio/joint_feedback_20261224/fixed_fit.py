"""Run the bounded optimizer-input rounding control from stable_fit."""
from stable_fit import run as train


def run(data,fresh,initial,guard,out):
    train(data,fresh,initial,guard,out,quantized=True)
