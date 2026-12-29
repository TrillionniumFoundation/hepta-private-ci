"""Existing event and lexical probes, all 208 tensors, byte-exact cold rollback."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from field import (DRIVE,MANIFEST,PARENT,SIZE,Local,dig,install,require,file_hash)
from route import reg,KEYS
from tools.hcsn.internal_edit_20261228.local import retention
from tools.hcsn.renewal_evidence_20261228.evaluate import scenarios
from tools.hcsn.renewal_evidence_20261228.transfer import contexts


class Interior(Local):
    def __init__(self,args,meta,changed):
        super().__init__(args.models/SIZE,args.installed/SIZE,DRIVE)
        require(self.identity==MANIFEST,'base model')
        self.patches=meta['patches'] if changed else {}
        self.applied=set()
        self.location=args.patch
        self.expected=meta['edited'] if changed else PARENT

    def weight(self,k):
        w=super().weight(k)
        if k in self.patches:
            entry=self.patches[k]
            install(w,entry['block'],entry['site'],self.location,entry)
            self.applied.add(k)
        return w

    def check(self):
        require(set(self.patches)==self.applied and self.used==set(self.tensors)
                and self.modified=={'blocks.0.drive.weight'},'coverage')

    def start(self):
        self.applied.clear()
        self.used.clear()
        self.modified.clear()

    def checkpoint(self):
        self.start()
        acc=sha256()
        for name in self.tensors:
            acc.update(self.weight(name).data)
        self.check()
        require(acc.hexdigest()==self.expected,'all tensor digest')
        return self.expected

    def phrases(self):
        self.start()
        raw,decoded,_=self.probe(np.arange(765))
        require(len(self.used)==6 and not self.applied,'local probe')
        require(dig(decoded[:733])==self.m['lexicon_sha256'] and not np.any(decoded[733:]),'phrase reader')
        return dict(raw=dig(raw),decoded=dig(decoded),phrases=dig(decoded[:733]),blank_count=32)

    def test(self,x):
        self.start()
        h,heads,_=self.forward(x)
        self.check()
        return heads,dict(hidden=dig(h),heads={k:dig(v) for k,v in heads.items()})


def run(args):
    start=perf_counter_ns()
    meta=reg(args)
    series,events,_=scenarios()
    extra,x,_,_=contexts()
    n=len(series)
    def actions(scores):
        allowed=events[n:,:,12:16]>0
        masked=np.where(allowed,scores['ACT'][n:],-np.inf)
        return np.argmax(np.concatenate((np.zeros_like(masked[:,:,:1]),masked),axis=-1),axis=-1)
    details={}
    def run_one(mode):
        started=perf_counter_ns()
        with Interior(args,meta,mode=='edited') as model:
            checkpoint=model.checkpoint()
            phrases=model.phrases()
            heads,observed=model.test(events)
            transfer,new=model.test(x)
        details[mode]=dict(checkpoint=checkpoint,lexical=phrases,main=observed,extra=new,
                           elapsed_ns=perf_counter_ns()-started)
        return heads,transfer
    before,original=run_one('parent')
    after,updated=run_one('edited')
    returned,recovered=run_one('restored')
    require(all(np.array_equal(before[k],returned[k]) and np.array_equal(original[k],recovered[k])
                for k in before) and all(details['parent'][k]==details['restored'][k]
                for k in ('checkpoint','lexical','main','extra')),'cold rollback')
    errors={k:float(abs(before[k]-after[k]).max()) for k in before}
    transfer_errors={k:float(abs(original[k]-updated[k]).max()) for k in original}
    active=actions(before)
    switched=actions(after)
    changes=int(np.count_nonzero(active!=switched))
    main=retention(series,before['PRED'],after['PRED'])
    other=retention(extra,original['PRED'],updated['PRED'])
    same=details['parent']['lexical']==details['edited']['lexical']
    require(main['n']==590 and other['n']==197 and active.size==1024,'old panels')
    return dict(details=details,events=dig(events),transfer=dig(x),main=main,extra=other,
              max_error=errors,extra_max_error=transfer_errors,action_count=active.size,
              changes=changes,phrases_identical=same,threshold=1e-4,
              passed=bool(same and changes==main['threshold_flips']==other['threshold_flips']==0
                          and max(*errors.values(),*transfer_errors.values())<=1e-4),
              max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              total_elapsed_ns=perf_counter_ns()-start,script=file_hash(Path(__file__)))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('repo','report','models','installed','patch'):
        p.add_argument(k,type=Path)
    print(json.dumps(run(p.parse_args()),indent=2,allow_nan=False,sort_keys=True))
