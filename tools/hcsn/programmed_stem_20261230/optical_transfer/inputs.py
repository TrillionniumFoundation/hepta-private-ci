"""Precommitted optical intensity and geometry conversion, without target labels."""
from pathlib import Path
import gzip, hashlib, json, struct, sys
import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0, str(ENGINE))
FREEZE = '5466204e6b3b11ba2e12f2ae41ac146fabf30b503012b63b6bcd96607817cff2'


def check(ok, what):
    if not ok:
        raise ValueError(what)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def protocol():
    raw = (HERE / 'FROZEN.json').read_bytes()
    check(digest(raw + (HERE / 'PROTOCOL_ZH.md').read_bytes()) == FREEZE, 'protocol')
    plan = json.loads(raw)
    for name, pin in plan['pins'].items():
        if '/' in name:
            check(digest((ENGINE / name).read_bytes()) == pin, name)
    return plan


PLAN = protocol()
from mnist_replay import geometry as G


def fetch_usps():
    """Explicit opt-in to the original, hash pinned public file only."""
    from urllib.request import urlopen
    with urlopen(PLAN['USPS']['url'], timeout=30) as f:
        raw = f.read(1_000_000)
    check(digest(raw) == PLAN['USPS']['sha256'], 'zip.test.gz')
    return raw


def usps(raw):
    u = PLAN['USPS']
    check(digest(raw) == u['sha256'], 'zip.test.gz')
    rows = gzip.decompress(raw).splitlines()
    check(len(rows) == u['rows'], 'USPS rows')
    # Keep the first field as raw bytes. Only the scorer can call labels().
    fields = [row.split(maxsplit=1) for row in rows]
    a = np.stack([np.fromstring(row[1].decode('ascii'), sep=' ') for row in fields])
    check(a.shape == (u['rows'], 256) and np.isfinite(a).all() and
          a.min() >= -1 and a.max() <= 1, 'USPS grid')
    def labels():
        y = np.array([float(row[0]) for row in fields])
        check(np.array_equal(y, y.astype(int)), 'USPS labels')
        y = y.astype(int)
        check(np.bincount(y).tolist() == u['counts'], 'USPS counts')
        return y, digest(raw)
    return (a.reshape(-1,16,16) + 1) / 2, labels, digest(raw)


def qmnist(directory):
    rec = PLAN['QMNIST']
    def read(image):
        name, header, fmt = (
            ('qmnist-test-images-idx3-ubyte.gz', (2051,60000,28,28), 'u1') if image else
            ('qmnist-test-labels-idx2-int.gz', (3074,60000,8), '>i4'))
        data = (directory / name).read_bytes()
        check(digest(data) == PLAN['pins'][name], name)
        buf = gzip.decompress(data)
        check(struct.unpack_from('>' + 'I'*len(header), buf) == header, 'IDX header')
        a = np.frombuffer(buf, dtype=fmt, offset=4*len(header)).reshape(header[1:])
        selected = a[rec['start']:rec['stop']]
        return (selected if image else selected[:,0].astype(int)), digest(data)
    x, fingerprint = read(True)
    return x, lambda: read(False), fingerprint


def project(image, ref, arm):
    """Same normalized pixel cells and zero exterior at either resolution."""
    n = image.shape[1]
    check(image.shape[1:] == (n,n) and n in (16,28), 'image shape')
    check(arm in PLAN['fronts'], 'front')
    maximum = 1 if n == 16 else 255
    check(np.isfinite(image).all() and 0 <= image.min() <= image.max() <= maximum,
          'gray level')
    if arm == 'whole':
        bounds = np.broadcast_to(n * np.arange(9) / 8, (len(image),2,9))
    else:
        mu, sigma = G.moments(image)
        goal, disp = ref
        scale = np.clip(disp / sigma, .75, 1.75)
        scale[:,1] = scale[:,0]
        bounds = n * (mu[:,:,None] + (np.arange(9)/8 - goal[:,None]) / scale[:,:,None])
    low, high = bounds[:,:,:-1,None], bounds[:,:,1:,None]
    j = np.arange(n)
    coeff = np.maximum(0, np.minimum(high,j+1)-np.maximum(low,j)) / (high-low)
    check(np.max(coeff.sum(-1)) <= 1 + 1e-12, 'area')
    a = coeff[:,0] @ image.astype('f8') @ coeff[:,1].transpose(0,2,1)
    grid = np.rint(a * (16./maximum)).clip(0,16).astype('u1')
    if n == 28:
        check(np.array_equal(grid, G.convert(image, ref, arm)), 'upstream grid')
    return grid
