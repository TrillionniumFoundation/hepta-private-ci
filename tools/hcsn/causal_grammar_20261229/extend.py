"""Secondary replication after inspecting the primary 0.1B result."""
import argparse
import tempfile
from pathlib import Path
import trial_grammar
from grammar import reader,check,save,Native


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=('0.5B','1B'))
    p.add_argument('books',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    check(not args.out.exists(),'output')
    # Keep the exact first experiment source and data selection.
    def choose_size(_):
        check(_=='0.1B','baseline identity')
        return reader(args.size)
    trial_grammar.reader=choose_size
    with tempfile.TemporaryDirectory() as tmp:
        r=trial_grammar.test(args.books,Native(tmp))
    check(r['size']==args.size,'selected profile')
    r['after_primary']=True
    save(args.out,r)
    print(r['size'],r['totals'],r['delta'])
