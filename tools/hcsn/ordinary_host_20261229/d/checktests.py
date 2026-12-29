"""Type-check production libraries and tests without running or linking the tests."""
from hashlib import sha256
from pathlib import Path
import argparse
import catalog
import port

def build(latest):
    src=catalog.build(latest).decode()
    src=port.once(src,'"--lib","-p"','"--lib","--tests","-p"')
    src=port.once(src,"log=dst/'check_c2.log'","log=dst/'check_c_tests.log'")
    compile(src,'check-tests','exec')
    return src.encode()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('latest',type=Path)
    parser.add_argument('output',type=Path)
    a=parser.parse_args()
    script=build(a.latest)
    with a.output.open('xb') as f:f.write(script)
    print(len(script),sha256(script).hexdigest())
