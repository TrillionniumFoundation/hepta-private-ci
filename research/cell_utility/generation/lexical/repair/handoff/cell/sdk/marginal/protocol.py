"""Local ephemeral pipe, no external device or account."""
import struct

ARMS = ("L", "LA", "LB", "LAB", "M", "H", "deny")
PANELS = ("on", "off")
N = 162
R = 32
# The order of integers is internal to this one synthetic application.
ASK, ALLOW, SEARCH, BASE, OUTER, CHECK, FINISH = 0, 1, 2, 3, 12, 13, 14
COMPLETE, NO_CONSENSUS, DENIED = range(3)
COUNTERS = ("model_calls", "interruptions", "approved", "entered", "denied", "writes", "checks")
CLOSE = struct.Struct("B"*(1+len(COUNTERS)))
