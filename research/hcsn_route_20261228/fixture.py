"""Generate a Rust literal from the wholly synthetic, non-dataset end-to-end packet."""
from pathlib import Path
import argparse
if __package__:
    from .serve_test import Route,packet,recover
else:
    from serve_test import Route,packet,recover

if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ('models','drives','patch'):
        p.add_argument(name,type=Path)
    args = p.parse_args()
    r = Route('0.1B',args.models,args.drives,args.patch)
    frame = r.consume(r.envelope(**packet(0)))
    words,memory,enabled = recover(frame)
    get = [int(x.argmax())+1 if enabled[0,i] else 0 for i,x in enumerate(words)]
    print('const EXAMPLE: [i64;186] = '+str(frame[0].tolist())+';')
    print('const EXPECTED: [usize;3] = '+str(get)+';')
