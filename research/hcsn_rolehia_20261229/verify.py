"""Offline reproducibility entry point. No accelerator, training or execution service."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import cases
import records
import sources
from native import HERE, Offline

if not __debug__:
    raise RuntimeError('run the verifier with assertions enabled')


def run(repo):
    with TemporaryDirectory(dir=HERE) as scratch:
        model = Offline(scratch)
        replay = records.replay(model,repo)
        origin = sources.origin(repo,replay['by_size'])
        data = dict(hia=model.info, public_inputs={**records.PINS,**sources.PINS},
                    replay=replay, input_origin=origin, role_edges=cases.role_edges(model),
                    law_checks=cases.legal(model), negative=cases.rejection(model),
                    partial_observation=cases.missing_observations(model),
                    ordered_counts=sources.validate_ordered(model),
                    ordered_counterexample=sources.ordered_worlds(model))
    return (json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('repo',type=Path,help='public checkout containing frozen research and tools')
    p.add_argument('--emit',type=Path,help='write a fresh evidence file instead of comparing')
    a = p.parse_args()
    data = run(a.repo.resolve())
    if a.emit:
        a.emit.write_bytes(data)
    elif (HERE/'evidence.json').read_bytes()!=data:
        raise AssertionError('evidence differs, including compiler provenance')
    print(sha256(data).hexdigest())


if __name__=='__main__':
    main()
