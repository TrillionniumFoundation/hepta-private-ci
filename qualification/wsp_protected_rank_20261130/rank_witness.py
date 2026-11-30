"""Exact dyadic full-rank witnesses; separate from rounded execution semantics."""
import hashlib
import struct

PRIME = (1 << 31) - 1
MAX_WIDTH = 49
MAX_ROWS = 2048


def word_residue(word):
    if type(word) is not int or not 0 <= word < 1 << 64:
        raise ValueError("binary64 word required")
    exponent = (word >> 52) & 2047
    if exponent == 2047:
        raise ValueError("finite binary64 required")
    mantissa = word & ((1 << 52) - 1)
    if exponent:
        mantissa |= 1 << 52
    shift = exponent - 1075 if exponent else -1074
    # 2**31 == 1 modulo the fixed odd prime, also for negative exponents.
    residue = (mantissa % PRIME) * pow(2, shift % 31, PRIME) % PRIME
    return -residue % PRIME if word >> 63 else residue


def row_residues(raw, width):
    if type(raw) is not bytes or len(raw) != 8 * width:
        raise ValueError("complete little-endian binary64 row")
    return [word_residue(word) for word in struct.unpack("<" + "Q" * width, raw)]


def determinant(raw_rows, width):
    """Independent square elimination, including actual row-swap parity."""
    if len(raw_rows) != width:
        raise ValueError("square witness required")
    matrix = [row_residues(raw, width) for raw in raw_rows]
    result = 1
    for column in range(width):
        pivot = next((i for i in range(column, width) if matrix[i][column]), None)
        if pivot is None:
            return 0
        if pivot != column:
            matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
            result = -result % PRIME
        diagonal = matrix[column][column]
        result = result * diagonal % PRIME
        inverse = pow(diagonal, -1, PRIME)
        for i in range(column + 1, width):
            scale = matrix[i][column] * inverse % PRIME
            for j in range(column, width):
                matrix[i][j] = (matrix[i][j] - scale * matrix[column][j]) % PRIME
    return result


def witness(rows, width=49, max_rows=2048, budget=lambda: None):
    """Stop at first full-rank witness or the frozen scan cap, never infer deficiency."""
    if (type(width) is not int or not 1 <= width <= MAX_WIDTH
            or type(max_rows) is not int or not 1 <= max_rows <= MAX_ROWS):
        raise ValueError("fixed witness bounds")
    basis, selected, scanned = {}, [], 0
    operations = 0
    iterator = iter(rows)
    while scanned < max_rows and len(basis) < width:
        budget()
        try:
            identity, raw = next(iterator)
        except StopIteration:
            break
        vector = row_residues(raw, width)
        scanned += 1
        for column in sorted(basis):
            scale = vector[column]
            if scale:
                for j in range(column, width):
                    vector[j] = (vector[j] - scale * basis[column][j]) % PRIME
                    operations += 1
        column = next((j for j, x in enumerate(vector) if x), None)
        if column is None:
            continue
        inverse = pow(vector[column], -1, PRIME)
        basis[column] = [x * inverse % PRIME for x in vector]
        selected.append(dict(identity=identity, row_sha256=hashlib.sha256(raw).hexdigest(),
                             row_f64_le_hex=raw.hex(), pivot_column=column))
    budget()
    full = len(basis) == width
    det = determinant([bytes.fromhex(x["row_f64_le_hex"]) for x in selected], width) if full else None
    if full and not det:
        raise ArithmeticError("independent determinant rejected the proposed witness")
    budget()
    return dict(schema="hepta-dyadic-full-rank-witness-v1", prime=PRIME, width=width,
                scanned_rows=scanned, modular_rank_lower_bound=len(basis),
                determinant_mod_prime=det, exact_dyadic_full_column_rank=full,
                status="FULL_COLUMN_RANK_CERTIFIED" if full else "INCONCLUSIVE",
                witness_rows=selected, modular_elimination_updates=operations,
                scientific_scope="Exact dyadic/real affine equality only; no rounded-logit or policy impossibility claim.")
