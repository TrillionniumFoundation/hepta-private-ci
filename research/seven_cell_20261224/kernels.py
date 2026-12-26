"""Materialize three original, byte-pinned HIA kernels from a separate Git checkout."""
import hashlib
from pathlib import Path
import sys
import tarfile

SOURCE_REV = "3a6be922e44081db8c0c28a3970d43838e8f016e"
INPUTS = {
    "quarter": (
        "mem_conditional_credit_v1/hia/application_preregister_v2/APPLICATION_INPUT_V1.tar.gz",
        "debe8ef0f30933b8d8f4afd2a911a1a192ab8989dbeed3ff0486b61c50ef590a",
        "build/libmem_direct_quarter.so",
        "aeeeaf8824a93a13626c59d3bc26d91c7485c9111919a6049e0f19c052830571",
    ),
    "trace": (
        "version_trace_q24_v1/application_cloud_v1/APPLICATION_INPUT_V1.tar.gz",
        "89aa90e0d1ffaa6385507aad3cdcc0df44279db46520c20953b27f80e287634d",
        "build/libversion_trace.so",
        "160c7044eadcf84925ee2488e5bfd1042c8e76558ddfb5d340e07f60ce1a9668",
    ),
    "memory": (
        "persistent_frame_validation/cloud-payload.tar.gz",
        "14a617ed6478be460b5006322b26ae69cc3b3452f2ee0a970bdf0c531b4db64d",
        "libcell_persistent_register_q24.so",
        "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8",
    ),
}


def extract(checkout, destination):
    destination.mkdir(mode=0o700)
    for kernel, (path, expected, member, digest) in INPUTS.items():
        archive = checkout / "research/cell_system_audit_20261223" / path
        if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Wrong source archive. Use {SOURCE_REV}")
        with tarfile.open(archive, "r:gz") as source:
            entry = source.getmember(member)
            if not entry.isfile() or not 0 < entry.size <= 8 << 20:
                raise ValueError(member)
            data = source.extractfile(entry).read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(member)
        with (destination / (kernel + ".so")).open("xb") as out:
            out.write(data)
        print(kernel, len(data), digest)


if __name__ == "__main__":
    extract(Path(sys.argv[1]), Path(sys.argv[2]))
