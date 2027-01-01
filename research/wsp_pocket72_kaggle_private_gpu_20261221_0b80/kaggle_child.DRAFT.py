"""New session child. Imported only by its fixed -I -B bootstrap."""
import os
from pathlib import Path
import sys
from kaggle_contract import EVENT, NATIVE_INPUT_NAME, RESOURCE_NAME, native_binding, pin, need
from kaggle_io import read, unique
from kaggle_resources import gpu_child_main


def main(protocol_pin):
    root = Path('/tmp') / EVENT
    framework, work, inputs = (root / name for name in ('framework', 'work', 'inputs'))
    need(Path(__file__).resolve() == framework / 'kaggle_child.py'
         and Path.cwd() == work and sys.flags.isolated and sys.dont_write_bytecode,
         'CHILD_FIXED_ISOLATED_ENTRY')
    need(os.getpid() == os.getpgrp() == os.getsid(0), 'CHILD_OWN_NEW_SESSION')
    protocol_raw = read(inputs / 'SCIENCE_PROTOCOL.json', 65536, protocol_pin, private=True)
    protocol = unique(protocol_raw)
    attestation = work / NATIVE_INPUT_NAME
    native = unique(read(attestation, 65536, private=True))
    binding = native_binding(native, protocol, pin(protocol_raw))
    gpu_child_main(binding, str(framework / 'kaggle_science_entry.py'), str(work), str(inputs),
                   str(attestation), RESOURCE_NAME)
