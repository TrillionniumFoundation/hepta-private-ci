"""Pinned Flickr8k, noncommercial research and education. No corpus output."""
from base64 import b64decode
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
from PIL import Image
from scipy.fft import dctn
from scipy.ndimage import sobel

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".inputs"
PHOTO_REV = "7e2861320ed983dd629ab762012eceeb28896d82"
WORDS_REV = "68f8949f34ecb602636515511a8d8e80efc6c185"
ROOT = "https://raw.githubusercontent.com/"
PHOTO_URL = ROOT + "dongooree/Flickr8k/" + PHOTO_REV + "/Flicker8k_Dataset/"
WORDS_URL = ROOT + "LijTesfaye/Flickr8k_Images_Dataset/" + WORDS_REV + "/Flickr8k_text.zip"
TEXT_HASH = "4992ddc8110e9aa49da5bf698522b0c8f11c448814a488584ee6bf040e5137e7"
IMAGE_HASH = "bf5b0052c8c250c210ca5e9cc3593b387d0dad086a1e1a69a33a32ea5ec9b419"
N, M, T = 160, 64, 16


def captions():
    source = CACHE/"text.zip"
    if source.is_file():
        data = source.read_bytes()
    else:
        with urlopen(WORDS_URL, timeout=60) as response:
            data = response.read(2340802)
    if sha256(data).hexdigest() != TEXT_HASH:
        raise ValueError("caption archive SHA-256 mismatch")
    with ZipFile(BytesIO(data)) as z:
        groups = []
        for split, expected, size in [("train", 6000, N), ("test", 1000, M)]:
            names = z.read(f"Flickr_8k.{split}Images.txt").decode().splitlines()
            if len(names) != expected or len(set(names)) != expected:
                raise ValueError("source split")
            groups.append(sorted(names, key=lambda v: sha256(v.encode()).digest())[:size])
        ids = groups[0] + groups[1]
        if len(set(v.split("_")[0] for v in ids)) != N+M:
            raise ValueError("duplicated original ID")
        labels = {k:[None]*5 for k in ids}
        for line in z.read("Flickr8k.token.txt").decode("utf8").splitlines():
            key, text = line.split("\t",1)
            name, i = key.rsplit("#",1)
            if name in labels:
                if not re.fullmatch(r"[0-9]+_[a-zA-Z0-9_]+\.jpg", name) or labels[name][int(i)] is not None:
                    raise ValueError("unexpected ID")
                labels[name][int(i)] = text
        if not all(t for group in labels.values() for t in group):
            raise ValueError("missing caption")
    return labels


def local_cache():
    data = {}
    for path in CACHE.glob("*.jsonl"):
        with path.open() as stream:
            for line in stream:
                name, git_id, text = json.loads(line)
                buf = b64decode(text, validate=True)
                blob_hash = sha1(b"blob " + str(len(buf)).encode() + b"\0" + buf).hexdigest()
                if blob_hash != git_id or name in data:
                    raise ValueError("source blob mismatch")
                data[name] = buf
    return data


def read_images(labels):
    cache = local_cache()
    def fetch(name):
        if name in cache:
            return cache[name]
        with urlopen(PHOTO_URL+name, timeout=45) as response:
            return response.read(2**21)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(fetch, labels))
    digest = sha256(b"".join(sha256(x).digest() for x in rows)).hexdigest()
    if digest != IMAGE_HASH:
        raise ValueError(f"image aggregate SHA-256 mismatch {digest}")
    pixels = []
    for row in rows:
        with Image.open(BytesIO(row)) as image:
            pixels.append(np.asarray(image.convert("RGB").resize((64,64), Image.Resampling.BILINEAR)))
    images = np.stack(pixels)
    if len({sha256(x.tobytes()).digest() for x in images}) != len(images):
        raise ValueError("duplicate transformed image")
    return images, sum(map(len, rows))


def min_distance(images, n):
    gray = images.astype(np.float64).reshape(-1, 32, 2, 32, 2, 3).mean((2,4,5))
    block = dctn(gray, axes=(1,2), norm="ortho")[:, :8, :8].reshape(-1,64)
    bits = block > np.median(block, axis=1, keepdims=True)
    return int((bits[:n, None] != bits[None, n:]).sum(2).min())


def image_features(images):
    """Sixteen row-major regions with color moments, hue and oriented gradients."""
    rgb = images.astype(np.float64)/255.
    def regions(a):
        return a.reshape(len(a),4,16,4,16,-1).transpose(0,1,3,2,4,5).reshape(len(a),T,256,-1)
    lum = rgb @ np.array([.299,.587,.114])
    # scipy.ndimage.sobel smooths all other axes. Operate on a single
    # luminance plane at a time, never across the image index.
    dx, dy = (np.stack([sobel(plane, axis=j, mode="reflect") for plane in lum])
              for j in (1,0))
    mag = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx) % np.pi
    bins = np.floor(8*ang/np.pi).astype(int) % 8
    hist = np.stack([regions(mag*(bins == i)).mean(2)[:,:,0] for i in range(8)], -1)
    grad = np.sqrt(hist/(1e-6+hist.sum(-1, keepdims=True)))
    r,g,b = np.moveaxis(rgb,-1,0)
    hue = np.arctan2(np.sqrt(3.)*(g-b), 2*r-g-b) % (2*np.pi)
    chroma = rgb.max(-1)-rgb.min(-1)
    categories = np.where(chroma > .15, (hue*8/(2*np.pi)+.5).astype(int)%8,
                          8+np.minimum((lum*3).astype(int), 2))
    colors = np.stack([regions(categories==j).mean(2)[:,:,0] for j in range(11)],-1)
    pixels = regions(rgb)
    return np.concatenate([pixels.mean(2), pixels.std(2), np.sqrt(colors),
                           grad, regions(mag).mean(2)], axis=-1)


STOP = set("a an the in of to on at is are and or for it its this that there has have with from as by".split())


def tokenize(sentence):
    tokens = re.findall("[a-z]+", sentence.lower())
    return ([w for w in tokens if w not in STOP] or ["other"])[:T]


def text_features(labels, n=N):
    groups = [[tokenize(s) for s in group] for group in labels.values()]
    freq = Counter(w for group in groups[:n] for w in {x for seq in group for x in seq})
    vocab = {k:i+1 for i,k in enumerate(sorted(w for w in freq if freq[w] >= 2))}
    ids = np.full((len(groups), 5, T), -1, dtype=np.int32)
    for i,group in enumerate(groups):
        for j,tokens in enumerate(group):
            ids[i,j,:len(tokens)] = [vocab.get(w,0) for w in tokens]
    size = len(vocab)+1
    # Index 0 is UNK. The last lookup row is all zero for right padding.
    lookup = np.vstack([np.eye(size), np.zeros(size)])
    counts = lookup[ids].sum(2)
    idf = np.ones(size)
    for w,idx in vocab.items():
        idf[idx] = 1+np.log((n+1)/(1+freq[w]))
    idf[0] = 0.
    grams = np.log1p(counts)*idf
    known = lambda a: {tuple(seq) for row in a for seq in row}
    info = dict(vocab=size, unknown_fraction=round(float((ids[n:]==0).sum()/(ids[n:]>=0).sum()),6),
                no_known_words=int((grams[n:].sum(2)==0).sum()),
                shared_sequences=len(known(ids[n:]) & known(ids[:n])),
                distinct_test_sequences=len(known(ids[n:])))
    return ids, lookup*np.sqrt(size), grams, info


def data():
    labels = captions()
    images, byte_count = read_images(labels)
    distance = min_distance(images, N)
    if distance <= 6:
        raise ValueError("possible train-test duplicate")
    x = image_features(images)
    x = (x-x[:N].mean((0,1)))/(x[:N].std((0,1))+.01)
    ids, lookup, grams, info = text_features(labels)
    info.update(images_sha=IMAGE_HASH, captions_sha=TEXT_HASH, image_bytes=byte_count,
                photo_revision=PHOTO_REV, text_revision=WORDS_REV, splits=[N,M], min_phash=distance,
                normalized_duplicates=0, n_t=T, per_img=5)
    return x, ids, lookup, grams, info
