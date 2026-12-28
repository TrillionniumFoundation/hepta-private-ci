"""Synthetic storage checks; no model, world, Actor, or training."""
import json
import struct
import numpy as np
from tensor_io import TENSORS, encode_f32, decode_f32

def main():
    model = {"network": {k: np.linspace(-1, 1, int(np.prod(s))).reshape(s).tolist() for k,s in TENSORS}}
    encoded, mapping = encode_f32(model)
    decoded = decode_f32(encoded)
    for key,shape in TENSORS:
        assert np.array_equal(np.asarray(decoded[key]), np.asarray(model["network"][key]).astype("<f4").astype(np.float64))
    rejected = []
    for name,bad in [("trailing_byte", encoded+b"x"), ("short_data", encoded[:-4]), ("oversized_header", struct.pack("<Q",4097)+encoded[8:])]:
        try:decode_f32(bad)
        except (ValueError, IndexError):rejected.append(name)
        else:raise AssertionError("malformed format accepted: "+name)
    offset = mapping[2]["absolute_byte_offsets"][0]
    corrupt = encoded[:offset] + struct.pack("<I",0x7f800000) + encoded[offset+4:]
    try:decode_f32(corrupt)
    except ValueError:rejected.append("nonfinite_word")
    else:raise AssertionError("nonfinite word accepted")
    print(json.dumps({"status":"passed", "complete_four_tensor_roundtrip":True,
        "malformed_rejected":rejected, "actor_calls":0, "scientific_worlds_read":0}))

if __name__ == "__main__":
    main()
