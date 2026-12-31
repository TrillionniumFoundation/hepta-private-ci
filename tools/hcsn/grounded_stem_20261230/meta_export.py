"""Stream the existing joint checkpoint, with the newly assigned 160 neutral policies."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_physical import parents,need
if __name__=='__main__':
    bank,_,_,_,_,summary=parents(*map(Path,sys.argv[1:]))
    need(summary['mother']=='3eaf9fd77075064e750f1c65c99cc2fa3590f521cdc6a18f5611b02b7da4b0d1','parent')
    for spec in bank.prog.specs:
        sys.stdout.buffer.write(bank.w[spec.name])
