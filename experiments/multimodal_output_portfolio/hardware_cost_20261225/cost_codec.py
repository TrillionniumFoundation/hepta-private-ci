"""Time actual in-memory PNG and single-digit token codecs, without scoring."""
import hashlib
import io
import time
import numpy as np
from PIL import Image


def roundtrip(image_u8, token):
    """Return raw payload bytes, decoded pixels, identities and three timings.

    Admission, hashes, and equality checks are outside timed intervals. PNG
    encoding includes Image/BytesIO creation, save, byte extraction and cleanup.
    Decoding includes open/load, an owned uint8 array, metadata reads and cleanup.
    Token parsing for verification is outside its format-and-encode timing.
    """
    if (not isinstance(image_u8, np.ndarray) or image_u8.dtype != np.uint8
            or image_u8.shape != (64,)):
        raise ValueError('Expected the actual uint8 image with shape (64,)')
    if (isinstance(token, (bool, np.bool_)) or not isinstance(token, (int, np.integer))
            or not 0 <= token <= 9):
        raise ValueError('Expected one integer token in 0..9')

    started = time.perf_counter_ns()
    with io.BytesIO() as encoded:
        with Image.fromarray(image_u8.reshape(8, 8)) as image:
            image.save(encoded, format='PNG')
        png_bytes = encoded.getvalue()
    encode_ns = time.perf_counter_ns()-started

    started = time.perf_counter_ns()
    with io.BytesIO(png_bytes) as encoded:
        with Image.open(encoded) as image:
            image.load()
            decoded_u8 = np.array(image, dtype=np.uint8, copy=True).reshape(64)
            decoded_metadata = (image.format, image.mode, image.size)
    decode_ns = time.perf_counter_ns()-started

    started = time.perf_counter_ns()
    token_bytes = str(int(token)).encode('ascii')
    token_format_ns = time.perf_counter_ns()-started

    if decoded_metadata != ('PNG', 'L', (8, 8)):
        raise ValueError('Decoded PNG format, mode or dimensions changed')
    if not np.array_equal(decoded_u8, image_u8):
        raise ValueError('PNG roundtrip changed actual pixel words')
    if len(token_bytes) != 1 or int(token_bytes.decode('ascii')) != int(token):
        raise ValueError('Token roundtrip changed the sampled output')
    return {'encode_ns': encode_ns, 'decode_ns': decode_ns,
            'token_format_ns': token_format_ns, 'png_bytes': png_bytes,
            'token_bytes': token_bytes, 'decoded_u8': decoded_u8,
            'png_sha256': hashlib.sha256(png_bytes).hexdigest(),
            'token_sha256': hashlib.sha256(token_bytes).hexdigest()}
