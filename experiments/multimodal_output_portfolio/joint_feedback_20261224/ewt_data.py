"""Read verified UD English EWT r2.16 CoNLL-U locally. Persist no text in the repository."""
from pathlib import Path
import os
import re
import subprocess

import numpy as np
from av_data import digest, dump, identity
from av_extract import scripts
from clips import COMMIT
from rav_reader import LINES
from resource_opt import require

BLOBS = dict(train="34731d23bafeeff233fdcee18ffc0254b1aa0e28",
             dev="a994b6990643429070ecc6e236d26ad6a04bfefb",
             test="c59667960ae967636606f47bc35f132a5557ad39")
CODES = "IEO TIE IOM IWW TAI MTI IWL ITH DFA ITS TSI WSI".split()
LETTERS = "abcdefghijklmnopqrstuvwxyz "
TIMES = (4, 5, 6, 8)


def normalize(line):
    return " ".join(re.sub("[^a-z ]", "", line.lower()).split())


def exclusions(repo):
    rev = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"])
    require(rev.decode().strip() == COMMIT, "fixed source")
    prompts = ["".join(LETTERS[j] for j in a.argmax(1)) for a in scripts(repo, set(CODES)).values()]
    full = [normalize(s) for s in prompts+list(LINES)]
    require(len(full) == 14 and min(map(len, full)) >= 16, "text coverage")
    return full


def matrix(lines):
    raw = np.frombuffer("".join(lines).encode("ascii"), dtype=np.uint8)
    out = np.where(raw == 32, 26, raw-97)
    require(out.max() < 27, "alphabet")
    return out


def panel(root):
    seen, parts, info = set(), {}, {}
    prompts = exclusions(os.environ["CREMA"])
    for part, sha in BLOBS.items():
        path = root/("en_ewt-ud-"+part+".conllu")
        found = subprocess.check_output(["git", "hash-object", "--", str(path)]).decode().strip()
        require(found == sha, "original UD file")
        label = "# text = "
        lines = [normalize(s[len(label):]) for s in path.read_text().splitlines() if s.startswith(label)]
        blocked = {k[:16] for k in prompts}
        ok = []
        small = overlap = whole = duplicate = 0
        for line in lines:
            if len(line) < 16:
                small += 1
            elif any(item in line for item in blocked):
                overlap += 1
                whole += int(any(item in line for item in prompts))
            elif line in seen:
                duplicate += 1
            else:
                seen.add(line)
                ok.append(line)
        lengths = np.array(list(map(len, ok)), dtype=np.int64)
        starts = lengths.cumsum()-lengths
        if part == "train":
            allowed = lengths-15
            idx = np.arange(int(allowed.sum()))+np.repeat(starts-(allowed.cumsum()-allowed), allowed)
        else:
            idx = starts
        sel = np.lib.stride_tricks.sliding_window_view(matrix(ok), 16)[idx]
        stats = dict(sha=sha, sha256=digest(path), total=len(lines), short=small, excluded=overlap,
                     full=whole, repeated=duplicate, sentences=len(ok), windows=len(sel), chars=int(lengths.sum()))
        if part == "train":
            vocab = np.unique(sel.view("V16"))
            require(not np.isin(matrix([p[:16] for p in prompts]).view("V16"), vocab).any(), "target leak")
        else:
            novel = ~np.isin(sel.view("V16").ravel(), vocab)
            stats["novel"] = int(novel.sum())
            parts[part+"_novel"] = novel
        require(len(lines) == small+overlap+duplicate+len(ok) and len(sel) > 500, "accounting")
        parts[part] = sel
        info[part] = stats
    return parts, dict(corpora=info, prompts=len(prompts), plan=digest("EWT.md"), parser=digest(__file__),
                       revision=COMMIT, arrays=identity(parts))


if __name__ == "__main__":
    root = Path(os.environ["EWT_ROOT"])
    _, result = panel(root)
    print(dump(Path("ewt-data.json"), result))
