"""In-memory Flickr8k subset for non-commercial research/education only.

No HF account, downloaded code, archive extraction, or image redistribution.
The mirror uses split-local sample numbers. Join captions within each shard
and screen for pixel overlap across splits, not overlapping record numbers.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import re
import tarfile
from urllib.request import urlopen

import numpy as np
from PIL import Image
from scipy.fft import dctn

REVISION = "652f8f3b6030420c97cb1a0a0a11da3191f6ced2"
BASE = "https://huggingface.co/datasets/clip-benchmark/wds_flickr8k/resolve/" + REVISION
SHARDS = [
    ("train/0", 212377600, "6ff5f158efe4edf14e293d8d90026cd90d3c87225160168a14e34a3263010f6a"),
    ("train/1", 212787200, "a92204108442924bb3c973cb61698c8182817ab899660153e3cd1ca4247b9a39"),
    ("test/0",   27525120, "cb63298601b1c8408ce2440082cb012dd7e44f8ff9e0764680bb77857f72ae88"),
    ("test/1",   28559360, "8324ebf20c63c14a6021dec66b771f367a8da4d6c97b6c390a9a047fe6ad0079"),
    ("test/2",   28590080, "98a0dc614168be7d2137a1ad8f293b2e58f07dbcb07f24baef73fec55d204771"),
    ("test/3",   27842560, "ea4865b42393f25dd87fb8ada2973a933b3fb37d5f10454cd30aa4d2e7a8a8b6"),
    ("test/4",   27914240, "4a0525f117e753054d89cb8012180f8ff14075d7f712930d90e446a6f69a4cf5"),
]
LENGTH = 28


def decode(data, shard):
    photos, descriptions = {}, {}
    with tarfile.open(fileobj=BytesIO(data), mode="r:") as archive:
        for member in archive:
            if not member.isfile() or not re.fullmatch(r"s\d{7}\.(jpg|txt)", member.name):
                raise ValueError("unexpected member")
            key, ext = member.name.split(".")
            buf = archive.extractfile(member).read()
            if ext == "jpg" and key not in photos:
                with Image.open(BytesIO(buf)) as im:
                    photos[key] = np.asarray(im.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR))
            elif ext == "txt" and key not in descriptions:
                captions = buf.decode("utf8").splitlines()
                if len(captions) != 5 or any(not s.strip() for s in captions):
                    raise ValueError(f"bad caption count {shard} {key} {len(captions)}")
                descriptions[key] = captions
            else:
                raise ValueError("duplicate record")
    if photos.keys() != descriptions.keys():
        raise ValueError("orphan image or text")
    return [(key, photos[key], descriptions[key]) for key in sorted(photos)]


def fetch(shard):
    name, size, expected = shard
    for suffix in ("", "?download=true"):
        try:
            with urlopen(f"{BASE}/{name}.tar{suffix}", timeout=80) as response:
                data = response.read(size + 1)
            if len(data) != size or sha256(data).hexdigest() != expected:
                raise ValueError("download size or SHA-256")
            break
        except (OSError, ValueError) as exc:
            if suffix:
                raise RuntimeError(f"{name} download {type(exc).__name__} {getattr(exc,'code','')}") from None
    return decode(data, name)


def phash(images):
    # Four 8-bit sub-blocks per DCT dimension are not required. Compare the
    # full 64-bit sign patterns after mean pooling to grayscale 32 x 32.
    gray = images.astype(np.float32).reshape(-1, 32, 2, 32, 2, 3).mean((2, 4, 5))
    block = dctn(gray, axes=(1, 2), norm="ortho")[:, :8, :8].reshape(-1, 64)
    return np.packbits(block > np.median(block, axis=1, keepdims=True), axis=1)


def distinct(rows):
    seen, unique = set(), []
    for key, im, labels in rows:
        digest = sha256(im.tobytes()).digest()
        if digest not in seen:
            unique.append((key, im, labels))
        seen.add(digest)
    return unique


def split(training, testing):
    """Keep all unique test images. Discard exact and near training duplicates."""
    train, test = distinct(training), distinct(testing)
    a, b = [phash(np.stack([r[1] for r in group])) for group in (train, test)]
    bits = np.unpackbits(np.arange(256, dtype=np.uint8)[:, None], axis=1).sum(1)
    dist = np.concatenate([bits[x[:, None, :] ^ b[None, :, :]].sum(2).min(1)
                           for x in np.array_split(a, max(1, (len(a)+127)//128))])
    train = [row for row, d in zip(train, dist) if d > 6]
    hashes = [[sha256(r[1].tobytes()).digest() for r in group] for group in (train, test)]
    if not train or not test or set(hashes[0]) & set(hashes[1]):
        raise ValueError("failed image split")
    info = dict(n=[len(train), len(test)], raw_n=[len(training), len(testing)],
                removed_train_phash=int((dist <= 6).sum()), cross_exact=0,
                pixels_sha=[sha256(b"".join(v)).hexdigest() for v in hashes])
    return train, test, info


def words(rows, n):
    tokens = [[re.findall("[a-z]+(?:'[a-z]+)?|[0-9]+", s.lower())[:LENGTH] for s in group]
              for _, _, group in rows]
    counts = Counter(w for group in tokens[:n] for seq in group for w in seq)
    vocab = {w: i + 2 for i, w in enumerate(sorted(w for w in counts if counts[w] >= 3))}
    encoded = np.zeros((len(rows), 5, LENGTH), dtype=np.int64)
    for i, group in enumerate(tokens):
        for j, seq in enumerate(group):
            if not seq:
                raise ValueError("empty token stream")
            encoded[i, j, :len(seq)] = [vocab.get(w, 1) for w in seq]
    distinct_sequences = lambda seqs: {tuple(q) for row in seqs for q in row}
    train, test = map(distinct_sequences, [encoded[:n], encoded[n:]])
    info = dict(vocab=len(vocab)+2, heldout_unk=float(np.round(
        (encoded[n:] == 1).sum() / (encoded[n:] != 0).sum(), 6)),
        heldout_unique_text=len(test), shared_token_sequences=len(train & test))
    return encoded, info


def load():
    with ThreadPoolExecutor(max_workers=3) as pool:
        groups = list(pool.map(fetch, SHARDS))
    train, test = [sum(shards, []) for shards in (groups[:2], groups[2:])]
    for rows, count in ((train, 3000), (test, 1000)):
        if len(rows) != count or len(set(r[0] for r in rows)) != count:
            raise ValueError("wrong record count or duplicate split-local ID")
    train, test, info = split(train, test)
    rows = train + test
    images = np.stack([r[1] for r in rows])
    ids, word_info = words(rows, len(train))
    info.update(word_info, revision=REVISION, bytes=sum(v[1] for v in SHARDS), sha_verified=True)
    return images, ids, info
