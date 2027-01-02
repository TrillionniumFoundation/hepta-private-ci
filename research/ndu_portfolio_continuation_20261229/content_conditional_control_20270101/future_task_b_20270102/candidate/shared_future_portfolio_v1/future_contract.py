"""Pure byte transforms; the caller controls when future targets are revealed."""
import hashlib
import json
import struct

from shared_capture_joint_v1.prepare_capture_inputs import float32_table

_TABLE = float32_table()

SCORE_SPEC = {
    'schema': 'hepta.paired-future-image-video-score.v1',
    'past_frame_indices': [0, 1, 2, 3],
    'future_image_frame_index': 4, 'future_video_frame_indices': [4, 5, 6, 7],
    'image_crop': [2, 30, 2, 30], 'rgb_integer_weights': [77, 150, 29],
    'rgb_rounding_offset': 128, 'rgb_divisor': 256,
    'normalization': 'exact nearest-even binary32 of uint8/255, lifted to binary64 for scoring',
    'loss': 'math.fsum of binary64 squared residuals divided by exact element count',
    'missing_loss': 1, 'terminal_weights': ['-1/2', '-1/8', '-1/8', '-1/8', '-1/8'],
    'pairing': 'one capture contributes image future4 and video future4..7 together',
    'future_access': 'terminal scorer only after committed selected outputs and charged costs',
    'old_known_frame3_score_rule_is_incompatible': True,
}


def image_from_frame(frame):
    if type(frame) is not bytes or len(frame) != 3072:
        raise ValueError('one exact RGB32 frame')
    pixels = []
    for y in range(2, 30):
        for x in range(2, 30):
            off = 3*(32*y+x)
            red, green, blue = frame[off:off+3]
            pixels.append((77*red+150*green+29*blue+128)//256)
    return bytes(pixels)


def future_image(future):
    if type(future) is not bytes or len(future) != 12288:
        raise ValueError('four exact ordered future frames 4..7')
    return image_from_frame(future[:3072])


def frame_float32_bytes(frame):
    if type(frame) is not bytes or len(frame) != 3072:
        raise ValueError('one exact RGB32 frame')
    return b''.join(_TABLE[frame[3*(32*y+x)+c]]
                    for c in range(3) for y in range(32) for x in range(32))


def past_last_tensor_digest(past):
    if type(past) is not bytes or len(past) != 12288:
        raise ValueError('four exact observed frames 0..3')
    payload = frame_float32_bytes(past[9216:12288])
    metadata = json.dumps(['torch.float32', [1, 3, 32, 32]], separators=(',', ':')).encode()
    h = hashlib.sha256()
    for tag, data in ((b'T', metadata), (b'B', payload)):
        h.update(tag+struct.pack('<Q', len(data))+data)
    return h.hexdigest()


def target_vectors(future):
    gray = future_image(future)
    image = struct.unpack('<784f', b''.join(_TABLE[n] for n in gray))
    video = tuple(struct.unpack('<3072f', frame_float32_bytes(future[k*3072:(k+1)*3072]))
                  for k in range(4))
    return image, video
