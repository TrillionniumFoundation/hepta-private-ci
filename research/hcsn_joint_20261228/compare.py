"""Strict result comparison, excluding only host-dependent wall-clock fields."""
from pathlib import Path
import argparse
import json


def omit_cost(document,key):
    for name in {'results':['build','elapsed','timing'],'stress':['seconds'],
                 'exact':['install_seconds','seconds']}[key]:
        document.pop(name)
    if key=='results':
        document['control'].pop('trunk_seconds')
        document['control'].pop('first_seconds')
    return document


def compare(path,key):
    def read(source):
        values = [omit_cost(json.loads(v),key) for v in source.read_text().splitlines()]
        if [v['size'] for v in values]!=['0.1B','0.5B','1B']:
            raise ValueError('incomplete cohorts')
        return values
    if read(path)!=read(Path(__file__).with_name(key+'.jsonl')):
        raise ValueError('replay changed a non-timing field')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('key',choices=['results','stress','exact'])
    p.add_argument('path',type=Path)
    args = p.parse_args()
    compare(args.path,args.key)
    print('Non-timing fields match')
