"""Storage-budget wrapper; candidate arithmetic/source stays unchanged."""
from pathlib import Path
import importlib,sys
import event_io

root=Path(sys.argv[2]).resolve()
OriginalWriter=event_io.Writer

class SharedBudgetWriter(OriginalWriter):
    def __init__(self,target,cap=536870912):
        target=Path(target).resolve()
        used=sum(p.stat().st_size for name in ('generation','actor','candidate','evaluation')
                 if (root/name).resolve()!=target and (root/name).exists()
                 for p in (root/name).rglob('*') if p.is_file())
        super().__init__(target,cap=min(cap,536870912-used))

event_io.Writer=SharedBudgetWriter
sys.set_int_max_str_digits(50000)
raise SystemExit(importlib.import_module(sys.argv[1]).main(str(root)))
