"""从锁定的评分文件重跑各实验，逐字段核对归档，输出不含原始评分。"""
import os
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
import scipy


HERE = Path(__file__).resolve().parent
GENAI = ("generated", "coupling", "budget", "settlement", "information", "clock_scope", "visibility")
CREMA = ("pilot", "stability")


def differences(old, new, path=()):
    if isinstance(old, dict):
        if not isinstance(new, dict) or set(old) != set(new):
            raise AssertionError(f"{path}: 汇总字段有变化")
        for k, v in old.items():
            yield from differences(v, new[k], path + (k,))
    elif isinstance(old, list):
        if not isinstance(new, list) or len(old) != len(new):
            raise AssertionError(f"{path}: 数组长度有变化")
        for i, (a, b) in enumerate(zip(old, new)):
            yield from differences(a, b, path + (i,))
    elif type(old) in (int, float):
        if type(new) not in (int, float) or not math.isclose(old, new, rel_tol=0., abs_tol=1.e-9):
            raise AssertionError(f"{path}: 数值不同")
        yield abs(old - new)
    elif type(old) is not type(new) or old != new:
        raise AssertionError(f"{path}: 分类值不同")
    else:
        yield 0


def replay(name, args):
    script = HERE / (name + ".py")
    recorded = HERE / (name + "_results.json")
    raw = subprocess.check_output([sys.executable, "-B", str(script), *map(str, args)], cwd=HERE)
    delta = list(differences(json.loads(recorded.read_bytes()), json.loads(raw)))
    return dict(fields=len(delta), max_error=max(delta), source_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                archive_sha256=hashlib.sha256(recorded.read_bytes()).hexdigest())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("ratings", type=Path)
    p.add_argument("cache", type=Path, nargs="?")
    p.add_argument("extra", type=Path, nargs="?")
    p.add_argument("--group", choices=("genai", "crema", "both"), default="both")
    p.add_argument("--fetch", action="store_true")
    args = p.parse_args()
    if (args.cache is None) != (args.extra is None):
        p.error("如需音视频前缀实验，须同时指定缓存和补充目录")
    os.umask(0o077)
    root = args.ratings.resolve()
    record = {}
    if args.group != "crema":
        for name in GENAI:
            options = ["--fetch"] if args.fetch and name == "generated" else []
            record[name] = replay(name, [root, *options])
    if args.group != "genai":
        import panel
        panel.files(root, args.fetch)
        for name in CREMA:
            record[name] = replay(name, [root])
        if args.cache is not None:
            record["perception"] = replay("perception", [root, args.cache.resolve(), args.extra.resolve()])
    print(json.dumps(dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                          results=record, count=len(record), fields=sum(x["fields"] for x in record.values()),
                          max_error=max(x["max_error"] for x in record.values())), allow_nan=False))


if __name__ == "__main__":
    main()
