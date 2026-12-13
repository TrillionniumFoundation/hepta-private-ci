"""Fixed lexical policy. Labels identify predicates, never score targets."""
from feed import HERE
import re
PATTERNS={}
for row in (HERE/'semantics.tsv').read_text().splitlines():
    k,body=row.split('\t')
    assert k not in PATTERNS
    PATTERNS[k]=re.compile(r'(?<!\w)(?:'+body+r')(?!\w)')
assert len(PATTERNS)==150
def hits(s,scope):
    s=s.replace('’',"'").rstrip('?.!, ')
    return [key for key in scope if PATTERNS[key].search(s)]
def policies(s,z,w):
    return [bool(hits(s,scope))for scope in ((z,),(z,w),PATTERNS)]
