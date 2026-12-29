"""Signed two-slot mathematical specification, independent of Core construction."""
LIMIT = (1 << 64)-1


def decode(state):
    if type(state) is not int or not 0 <= state < (1 << 34):
        raise ValueError('reserved state bits')
    raw = state.to_bytes(8, 'little')
    values = [int.from_bytes(raw[0:2], 'little', signed=True),
              int.from_bytes(raw[2:4], 'little', signed=True)]
    validity = [(raw[4] & 1) != 0, (raw[4] & 2) != 0]
    if any(not -4096 <= value <= 4096 or (not valid and value != 0)
           for value,valid in zip(values,validity)):
        raise ValueError('invalid payload or empty slot')
    return values,validity


def encode(values, validity):
    raw = b''.join(value.to_bytes(2, 'little', signed=True) for value in values)
    raw += bytes([int(validity[0])+2*int(validity[1]),0,0,0])
    return int.from_bytes(raw, 'little')


def oracle(state, op, address, payload):
    try:
        values,validity = decode(state)
    except (ValueError,OverflowError):
        return LIMIT
    if op in (0,2):
        if address != 0 or payload != 0:
            return LIMIT
        return state if op == 0 else 0
    if op != 1 or address not in (0,1) or not -4096 <= payload <= 4096:
        return LIMIT
    values[address],validity[address] = payload,True
    return encode(values,validity)
