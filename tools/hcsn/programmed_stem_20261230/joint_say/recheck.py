"""Repeat eight initial Vosk development variants in fixed order."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))


def probe(page,bundle):
    from measure import ISOLATED,DEV,phrase,signal,cut
    from edits import variant
    from judge import judge
    report={}
    with judge(bundle) as j:
        for i in range(8):
            v=variant(page,i)
            rows=[]
            for line in ISOLATED+phrase(DEV):
                x=v(line)
                if line in ISOLATED:x=cut(x)
                transcript=j.transcript(x)[0]
                rows.append([line,transcript,signal(x)[-1]])
            report[i]=rows
    return report


def batch(page,bundle):
    import nasal,adjust
    for f,run in [('DEV8',probe),('DEVMORE',adjust.explore),('DEVNASAL',nasal.explore)]:
        data=run(page,bundle)
        raw=json.dumps(data,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n'
        print(f,'match',raw==Path(__file__).with_name(f+'.json').read_text(),flush=True)


if __name__=='__main__':batch(*map(Path,sys.argv[1:]))
