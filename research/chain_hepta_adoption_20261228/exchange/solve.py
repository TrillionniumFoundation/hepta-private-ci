"""Pool three centered feature summaries and emit a compact affine reader."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct

D = 144
K = 19
PARTICIPANTS = (2, 3, 4)
PACKET_BYTES = 106720


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def decode(blob):
    if len(blob) != PACKET_BYTES:
        raise ValueError("expected a 106720-byte feature summary")
    n, = struct.unpack_from("<Q", blob)
    data = struct.unpack_from("<13339d", blob, 8)
    if not n or not all(map(math.isfinite, data)):
        raise ValueError("expected a populated finite summary")
    gram = [[0.0] * D for _ in range(D)]
    at = D + K
    for i in range(D):
        for j in range(i, D):
            gram[i][j] = gram[j][i] = data[at]
            at += 1
    cross = [data[j:j+K] for j in range(at, len(data), K)]
    return n, data[:D], data[D:D+K], gram, cross


def pool(left, right):
    n, u, v, g, c = left
    m, w, y, h, e = right
    dx = [b-a for a, b in zip(u, w)]
    dy = [b-a for a, b in zip(v, y)]
    ratio = m / (n+m)
    factor = (m*n) / (m+n)

    def shift(a, b, delta):
        # Round the two-factor outer product before multiplying by the count.
        return [[(p+q) + factor*(x*z) for p, q, z in zip(row, other, delta)]
                for row, other, x in zip(a, b, dx)]

    return (n+m, [a+ratio*b for a, b in zip(u, dx)],
            [a+ratio*b for a, b in zip(v, dy)], shift(g, h, dx), shift(c, e, dy))


def solve_spd(matrix, targets):
    """Cholesky factorization with all right hand sides sharing one factor."""
    dim = len(matrix)
    lower = [[0.0] * dim for _ in range(dim)]
    for i in range(dim):
        row = lower[i]
        for j in range(i+1):
            pivot = matrix[i][j] - math.fsum(row[t]*lower[j][t] for t in range(j))
            row[j] = math.sqrt(pivot) if i == j else pivot/lower[j][j]
    output = []
    for column in zip(*targets):
        values = list(column)
        for i in range(dim):
            acc = math.fsum(lower[i][j]*values[j] for j in range(i))
            values[i] = (values[i]-acc)/lower[i][i]
        for i in reversed(range(dim)):
            acc = math.fsum(lower[j][i]*values[j] for j in range(i+1, dim))
            values[i] = (values[i]-acc)/lower[i][i]
        output.append(values)
    return list(zip(*output))


def fit(summary):
    n, mean, prior, gram, cross = summary
    scale = [math.sqrt(max(0.0, gram[i][i])/n) for i in range(D)]
    scale = [1.0 if x < 1e-6 else x for x in scale]
    a = [[g/(scale[i]*scale[j]) + (n*0.01 if j == i else 0.0)
          for j, g in enumerate(row)] for i, row in enumerate(gram)]
    rhs = [[item/s for item in row] for s, row in zip(scale, cross)]
    z = solve_spd(a, rhs)
    weights = [[coef/s for coef in row] for s, row in zip(scale, z)]
    intercept = [p - math.fsum(x*t for x, t in zip(mean, column))
                 for p, column in zip(prior, zip(*weights))]
    values = [coef for row in weights for coef in row] + intercept
    if not all(map(math.isfinite, values)):
        raise ArithmeticError("expected finite model")
    packed = struct.pack("<2755f", *values)
    rounded = struct.unpack("<2755f", packed)
    reconstructed = [[rounded[i*K+j]*scale[i] for j in range(K)] for i in range(D)]

    def residual(coeff):
        cols = list(zip(*coeff))
        return max(abs(math.fsum(x*y for x, y in zip(row, col))-b)
                   for row, target in zip(a, rhs) for col, b in zip(cols, target))

    return packed, dict(residual=residual(z), packed_residual=residual(reconstructed),
                        max_rounding=max(abs(x-y) for x, y in zip(values, rounded)))


def main():
    header = Path("header.bin").read_bytes()
    if not all(map(math.isfinite, struct.unpack("<18d", header))):
        raise ValueError("expected finite transform")
    packets = [Path(f"p{i}.bin").read_bytes() for i in PARTICIPANTS]
    summaries = list(map(decode, packets))
    total = pool(pool(summaries[0], summaries[1]), summaries[2])
    coefficients, diagnostics = fit(total)
    model = header + coefficients
    output = Path("model.bin")
    with output.open("xb") as file:
        file.write(model)
        file.flush()
        os.fsync(file.fileno())
    if output.read_bytes() != model:
        raise OSError("model readback failed")
    expanded = header + struct.pack("<2755d", *struct.unpack("<2755f", coefficients))
    result = dict(subjects=PARTICIPANTS, counts=[x[0] for x in summaries], n=total[0],
                  head=digest(header), statistics=list(map(digest, packets)),
                  input_bytes=len(header)+sum(map(len, packets)), bytes=len(model),
                  packed=digest(model), expanded=digest(expanded), **diagnostics)
    print(json.dumps(result, allow_nan=False, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
