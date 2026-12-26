"""Read-only 17 saved Q52 bridge outputs -> bounded create-only streaming tar/gzip.
No application import, model, fit, subprocess, deletion or science rerun.
Original H closure, application quality and transport success remain distinct.
"""
import gzip
import hashlib
import json
import os
import stat
import sys
import tarfile
import time
import zlib

ROOT = "/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1"
LEAF = "ndu-q52-projection-hia-282018167c22-v1"
INPUT = ROOT + "/run_v1"
OUTPUT_NAME = "retained_transport_v1"
OUTPUT = ROOT + "/" + OUTPUT_NAME
MANIFEST_NAME = "MANIFEST.json"
MANIFEST_PIN = {"bytes": 3700, "sha256": "c47ada5d2eb977cf3aeda0e360e6a0a654c20a017e3812ab8ea40a834f493704"}
SCIENCE_SOURCE = "f8cb944bfd7ab3d63b00652407281935a36c6422"
TERMINAL_SOURCE = "44d0868670fc72e60115245077822a18f31d27ef"
SCIENCE_H = "1a2b45b6229-d253-34ec9"
SCIENCE_DIGEST = "9876eb30723bd1940e72d43340ef72c32a57037fc66c39f7fc98de6e105318c2"
RUN_DIRS = ("build_inputs", "commands", "compiled", "execution_artifacts", "tmp")
MEMBER_NAMES = (
    "ADAPTER.json",
    "COMPARISON.json",
    "RESULT.json",
    "build_inputs/libq52_four_mass.so",
    "commands/connect24.argv.json",
    "commands/connect24.receipt.json",
    "commands/connect24.stderr.bin",
    "commands/connect24.stdin.bin",
    "commands/connect24.stdout.bin",
    "commands/rustc_q52_connection.argv.json",
    "commands/rustc_q52_connection.receipt.json",
