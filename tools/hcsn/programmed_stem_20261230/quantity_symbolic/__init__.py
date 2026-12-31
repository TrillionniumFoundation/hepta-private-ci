"""Independent exact symbolic candidates. Pure text -> canonical rational or None."""
from .field import image,NBITS,SIZE
from .reader import Solver

def answer(text,payload):
    return Solver(payload).answer(text)
