"""Swap only the address trace, using the analytic projections of each scale."""
import json
import sys
from lab import validate_files, sync_playwright, new_browser, new_page, episode, ThetaMemory, MEMORY
from scale_visit import Visit, SCALES


class VisitBank:
    def __init__(self, scale):
        self.address = {}
        self.visit = Visit(scale)

    def tick(self,key):
        self.visit.tick(self.address.setdefault(key, len(self.address)))

    def seen(self,key):
        return self.visit.seen(self.address.get(key, len(self.address)))


def main(outfile):
    validate_files()
    kernel = ThetaMemory(backend='hia')
    with sync_playwright() as p, open(outfile,'x') as f:
        b=new_browser(p)
        page=new_page(b,False)
        for task in MEMORY:
            for scale in SCALES:
                ok=0
                for seed in range(41000,41020):
                    r=episode(page,task,seed,'full',False,kernel,trace_factory=lambda: VisitBank(scale))
                    r['mode']='compiled-'+scale
                    ok+=r['ok']
                    print(json.dumps(r,separators=(',',':')),file=f,flush=True)
                print(task,scale,ok,flush=True)
        b.close()


if __name__=='__main__':
    main(sys.argv[1])
