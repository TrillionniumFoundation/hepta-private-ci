"""Ordinary telecom fits, never adapted to workflow or changed simulator variants."""
import json
from pathlib import Path
import sys

import tele_data as td
from source_effect_fit import setup,require


def bind(ordinary):
    corpus = td.archive(ordinary)
    result = {}
    banks = {}
    for topic in td.TOPICS:
        study = td.partition(corpus,topic)
        heads,metadata = setup(study)
        require(all(sum(v["by_role"])==v["rows"] for v in metadata.values()),"coverage")
        banks[topic] = heads
        result[topic] = dict(readouts=metadata,partitions=list(map(len,study.blocks)))
    return result,corpus,banks


if __name__=="__main__":
    print(json.dumps(bind(Path(sys.argv[1]))[0],sort_keys=True,separators=(",",":")))
