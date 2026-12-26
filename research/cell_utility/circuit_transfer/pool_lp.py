"""Independent LP check for all ordered replay comparisons, including equal histograms."""
import json
from itertools import permutations
from mixture_lp import check
from pool_dp import law
from teachers import HERE, require


def instances(packet):
    for part in packet['partitions'].values():
        for a,b in permutations(part,2):
            yield list(map(law,part[a])), list(map(law,part[b]))


if __name__ == "__main__":
    packet = json.loads((HERE/"pool_packet.json").read_bytes())
    results = check(instances(packet))
    require(results["comparisons"] == 330,"model pairs")
    print(json.dumps(results,indent=2,sort_keys=True))
