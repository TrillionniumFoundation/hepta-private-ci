"""Independent complete-frame integer semantics, not used to generate HIA."""

import struct

Q = 16777216
REJECT = 4294967295


def transition(source, output, workspace):
    if (len(source), len(output), len(workspace)) != (24, 16, 0):
        return REJECT, output
    operation, x, y = struct.unpack("<QQQ", source)
    if operation not in (1, 2) or not (0 <= x <= Q and 0 <= y <= Q):
        return REJECT, output
    if operation == 1:
        result = min(Q, (x + 4 * y) // 2), y // 2
    else:
        result = x // 2, min(Q, (y + 4 * x) // 2)
    return 16, struct.pack("<QQ", *result)
