"""Static symbol inventory for the frozen main and combined Rust trees.

The categories describe file paths. This is not a call graph. The scanner
counts literal spellings including imports, comments and cfg-gated code.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
PINS = ("c85ff8b89a7111f5deb37e0c42434ab78dac2026", "2399047e1810b88adcb018b7ec5642539c46a1c2")
KEYS = (
    "CellRoleV1", "CellKernelV1", "CellJournalPartitionV1", "TemporalTraceConfigV1",
    "SharedEncoderOwnerV1", "MultimodalStemRequestV1", "CellMemCreditOwnerV1",
    "CellSparseMemWitnessedReadSetV1", "CellVersionTracePortV1", "CellStateSplitPlanV1",
    "CellSplitExecutionPortsV1", "AgentdNeuronOwner", "AgentdLearningOwnerV1",
    "LearningIterationCoordinatorV1", "AgentdLearningPlasticityProducerV1",
    "load_plasticity_process_bootstrap_v1", "compose_plasticity_runtime_v1",
    "submit_parameter_plasticity_v1", "submit_topology_plasticity_v1",
)
PATTERN = re.compile(rb"\b("+b"|".join(k.encode() for k in KEYS)+rb")\b")
INDEX = re.compile(r"(?:^|[/_])(test|tests|testing|fixture|fixtures|benches|examples|mock|mocks)(?:[/_.]|$)")


def scan(rev):
    def git(*args):
        return subprocess.check_output(["git", "--no-lazy-fetch", *args], cwd=ROOT)
    listing = git("ls-tree", "-r", "-z", rev, "codex-rs").split(b"\0")[:-1]
    members, per_crate = [], Counter()
    for row in listing:
        head,path = row.split(b"\t", 1)
        if path.endswith(b".rs") and head.startswith((b"100644 ", b"100755 ")):
            members.append((head.split()[-1],path.decode()))
    counts = defaultdict(Counter)
    locations = defaultdict(list)
    agents = Counter()
    with subprocess.Popen(["git", "--no-lazy-fetch", "cat-file", "--batch"], cwd=ROOT,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for oid,path in members:
            proc.stdin.write(oid+b"\n")
            proc.stdin.flush()
            name, kind, size = proc.stdout.readline().split()
            raw = proc.stdout.read(int(size))
            if name != oid or kind != b"blob" or len(raw) != int(size) or proc.stdout.read(1)!=b"\n":
                raise ValueError(path)
            parts = path.split("/")
            test_path = bool(INDEX.search(path))
            category = "test_like" if test_path else "src" if "src" in parts else "elsewhere"
            per_crate[category]+=1
            for key in sorted(set(PATTERN.findall(raw))):
                k = key.decode()
                counts[k][category] += 1
                if category == "src":
                    if parts[1] == "hepta-agentd":
                        agents[k]+=1
                    locations[k].append(path)
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("read")
    spellings = {}
    for k in KEYS:
        spellings[k] = dict(by_file_type=dict(counts[k]), agentd_src=agents[k],
                            src_paths=locations[k])
    return dict(commit=rev, tree=git("rev-parse",rev+":codex-rs").decode().strip(),
                files=len(members), classes=dict(per_crate), markers=spellings,
                inventory_sha256=sha256(b"".join(oid+b" "+p.encode()+b"\0" for oid,p in members)).hexdigest())


if __name__ == "__main__":
    print(json.dumps(dict(main=scan(PINS[0]), candidate=scan(PINS[1])), sort_keys=True, indent=2))
