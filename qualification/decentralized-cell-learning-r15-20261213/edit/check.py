"""Sharp examples for the fallback guard and fast evidence checks."""
import struct
from pathlib import Path
import wire as w
import residual
from wire import np
D = Path(__file__).resolve().parent


def tiny():
    # Two large coefficients on an inactive input determine both scales.
    # The intercept alone separates the top two classes.
    matrix = np.array([[1., 1.], [0., 1e-3]], dtype='<f8')
    idx = np.zeros(62, '<u2')
    idx[0], idx[61] = 1, 2
    body = (struct.pack('<HHB', 0, 2, 2) + idx.tobytes() + bytes([0, 1]) + matrix.tobytes())
    a, b = np.zeros((62, 48), '<f8'), np.zeros((48, 27), '<f8')
    a[0, 0], a[61, 0], b[0, 1] = 1., 1e-3, 1.
    net = a.tobytes()+b.tobytes()
    x = np.zeros((1, 61), 'u1')
    for direct, packet in [(True, body), (False, net)]:
        want = w.evaluate({0: w.decode(packet, direct, 64)}, direct, x)
        assert want.tolist() == [1]
        for bits in (8, 16):
            state = {}
            w.install(state, w.packet({0: packet}, direct, bits), direct, bits)
            got, unsure = w.evaluate(state, direct, x, True)
            if bits == 8:
                assert got.tolist() == [0] and unsure.tolist() == [True]
            else:
                assert got.tolist() == [1]


def stress():
    rng = np.random.default_rng(291)
    x = rng.integers(0, 2, size=(1024, 61), dtype='u1')
    idx = np.arange(1, 63, dtype='<u2')
    for j in range(16):
        head = (struct.pack('<HHB', 0, 62, 27) + idx.tobytes() + bytes(range(27)) +
                rng.normal(size=(62, 27)).astype('<f8').tobytes())
        a = rng.normal(size=(62, 48))*(10**((j%7)-3))
        b = rng.normal(size=(48, 27))
        net = a.astype('<f8').tobytes()+b.astype('<f8').tobytes()
        for direct, data in [(True, head), (False, net)]:
            branches = {k: data for k in range(1+direct)}
            exact = {}
            w.install(exact, w.packet(branches, direct, 64), direct, 64)
            want = w.evaluate(exact, direct, x)
            for bits in (8, 16):
                loaded = {}
                w.install(loaded, w.packet(branches, direct, bits), direct, bits)
                got, unsure = w.evaluate(loaded, direct, x, True)
                assert not ((want != got) & ~unsure).any()


def progressive():
    rng = np.random.default_rng(12345)
    x = rng.integers(0, 2, size=(512, 61), dtype='u1')
    for direct in (True, False):
        a, b = {}, {}
        for j in range(8):
            if direct:
                k = 70
                chosen = rng.choice(np.arange(62, 1892), k, replace=False).astype('<u2')
                nc = 15+j
                label = rng.choice(27, nc, replace=False).astype('u1')
                ids = rng.permutation(62+k).astype('<u2')
                body = (struct.pack('<HHB', k, 61+k, nc)+chosen.tobytes()+ids.tobytes()+
                        label.tobytes()+rng.normal(size=(61+k, nc)).astype('<f8').tobytes())
                raw = {0: body, 1: body}
            else:
                raw = {0: rng.normal(size=48*(62+27)).astype('<f8').tobytes()}
            encoded = {q:w.encode(data, direct, 16) for q,data in raw.items()}
            msg = residual.transmit(a, encoded, direct, True)
            assert residual.unpack(b, msg, direct, True) == encoded
            assert a == b == encoded
            try:
                residual.unpack(b, msg, direct, True)
            except ValueError:
                pass
            else:
                raise AssertionError('previous snapshot replayed')
            extra = residual.extra(raw, a, direct)
            fine = residual.refine(b, extra, direct, w.decode)
            coarse = {q:w.decode(data, direct, 16) for q,data in encoded.items()}
            exact = {q:w.decode(data, direct, 64) for q,data in raw.items()}
            for q in raw:
                for it in ((2,) if direct else (0,2)):
                    assert np.all(np.abs(fine[q][it]-exact[q][it]) <= fine[q][it+1]+1e-14)
                    assert np.array_equal(fine[q][it+1]*256, coarse[q][it+1])
            p, uncertain = w.evaluate(fine, direct, x, True)
            assert not ((p != w.evaluate(exact,direct,x)) & ~uncertain).any()


if __name__ == '__main__':
    tiny()
    stress()
    progressive()
    print('Two rounding counterexamples and 65,536 guarded decisions passed.')
