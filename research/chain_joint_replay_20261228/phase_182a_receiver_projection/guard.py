#!/usr/bin/python3
"""Permit toolchain queries and a single package's test target, no dependency rebuilds."""
import os,sys,json,pathlib
argv=sys.argv[1:]
if '--crate-name'in argv and '--print'not in argv and not any(v.startswith('--print=')for v in argv):
    i=argv.index('--crate-name');crate=argv[i+1]
    passed=crate=='trnm_pon_node'and '--test'in argv and os.environ.get('CARGO_PKG_NAME')=='trnm-pon-node'
    record=dict(allowed=passed,crate=crate,test='--test'in argv,package=os.environ.get('CARGO_PKG_NAME'))
    with (pathlib.Path(__file__).resolve().parent/'compiles.jsonl').open('a')as f:f.write(json.dumps(record,sort_keys=True)+'\n')
    if not passed:raise SystemExit('No dependency compilation in this isolated verification')
os.execvp(argv[0],argv)
