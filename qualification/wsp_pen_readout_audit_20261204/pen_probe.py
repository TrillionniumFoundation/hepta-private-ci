from pathlib import Path
import base64
import ctypes
import hashlib
import io
import json
import struct
import time
import zipfile

import numpy as np

ROOT = Path(__file__).parent
LIB = ctypes.CDLL(str(ROOT / 'pen_scalar.so'))
LIB.pen_forward.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                           ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
MODEL = (ROOT / 'hcsn-pen-phase-v1.bin').read_bytes()
PIN = '2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74'
assert hashlib.sha256(MODEL).hexdigest() == PIN


def forward(rows, values=None):
    if values is None:
        values = np.frombuffer(MODEL, '<f4', offset=8).copy()
    values = np.ascontiguousarray(values, dtype=np.float32)
    rows = np.ascontiguousarray(rows, dtype=np.uint8)
    n = len(rows)
    feature = np.zeros((n, 48), np.float32)
    scores = np.zeros((n, 10), np.float32)
    spikes = np.zeros(n, np.uint16)
    LIB.pen_forward(values.ctypes.data, rows.ctypes.data, n, feature.ctypes.data,
                    scores.ctypes.data, spikes.ctypes.data)
    return feature, scores, spikes


def data():
    z = zipfile.ZipFile(ROOT / 'pendigits.zip')
    train = np.loadtxt(io.BytesIO(z.read('pendigits.tra')), delimiter=',', dtype=np.uint8)
    test = np.loadtxt(io.BytesIO(z.read('pendigits.tes')), delimiter=',', dtype=np.uint8)
    return train, test


def run():
    fixture = base64.b64decode((ROOT / 'hcsn-pen-phase-v1-rows.base64').read_text())
    assert hashlib.sha256(fixture).hexdigest() == '284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10'
    assert fixture[:8] == b'HCPRAW01'
    n, = struct.unpack_from('<I', fixture, 8)
    expected = [struct.unpack_from('<H16BBH10f', fixture, 12 + i * 61) for i in range(n)]
    raw = np.array([x[1:17] for x in expected], dtype=np.uint8)
    f, s, spikes = forward(raw)
    reference = np.array([x[19:] for x in expected], dtype=np.float32)
    assert np.array_equal(spikes, np.array([x[18] for x in expected], dtype=np.uint16))
    err = np.max(np.abs(s - reference))
    print('selected replay', {'rows': n, 'max_logit_error': float(err), 'class_equal': (s.argmax(1) == [x[17] for x in expected]).tolist()}, flush=True)
    assert err <= 0.003, err
    train, test = data()
    packet = b'PEN8RAW1' + struct.pack('<I', len(test)) + test[:, :16].copy().tobytes()
    assert hashlib.sha256(packet).hexdigest() == '6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81'
    t0 = time.perf_counter()
    ft, st, zt = forward(train[:, :16])
    fe, se, ze = forward(test[:, :16])
    raw_output = b'PENLOG01' + struct.pack('<I', len(test))
    raw_output += b''.join(struct.pack('<BH10f', int(np.argmax(s)), int(z), *s) for s, z in zip(se, ze))
    full_sha = hashlib.sha256(raw_output).hexdigest()
    details = {
        'model_sha256': PIN, 'train_rows': len(train), 'test_rows': len(test),
        'selected_max_error': float(err), 'full_scalar_sha256': full_sha,
        'full_reference_sha256': 'cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb',
        'full_reference_byte_equal': full_sha == 'cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb',
        'train_accuracy': float(np.mean(st.argmax(1)==train[:,-1])),
        'test_accuracy': float(np.mean(se.argmax(1)==test[:,-1])),
        'feature_seconds': time.perf_counter()-t0,
        'feature_std_min': float(ft.std(0).min()), 'feature_std_max': float(ft.std(0).max()),
        'augmented_condition': float(np.linalg.cond(np.c_[ft.astype(np.float64),np.ones(len(ft))])),
    }
    (ROOT/'probe_result.json').write_text(json.dumps(details, indent=2)+'\n')
    np.savez(ROOT/'features.npz', train_x=ft,train_y=train[:,-1],test_x=fe,test_y=test[:,-1],train_logits=st,test_logits=se)
    print(json.dumps(details, indent=2), flush=True)


if __name__ == '__main__':
    run()
