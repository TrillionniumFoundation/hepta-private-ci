"""Export only filtered training paragraphs and canonical location targets. Local use only."""
from collections import Counter
from pathlib import Path
import argparse,os,json,re
import openpi_grid as g
from openpi_score import reference
def prepare_training(root,dest):
    filtered,_,_=g.pages(root,'train')
    ordered=[];urls=[];topics={};qline={};aline={}
    for i,line in enumerate(g.source(root,'train').splitlines(),1):
        d=json.loads(line);info=d['question_metadata']
        if 'url' not in info:continue
        url=g.norm(info['url'])
        if url not in filtered:continue
        topics[url]=(g.norm(info['topic']).replace(' ','_'),info['url'])
        qline[d['id']]=i
    for i,line in enumerate(g.source(root,'train',True).splitlines(),1):
        m=re.match(rb'^\s*\{\s*"id"\s*:\s*("(?:[^"\\]|\\.)*")',line)
        if not m:m=re.search(rb',\s*"id"\s*:\s*("(?:[^"\\]|\\.)*")\s*\}\s*$',line)
        uid=json.loads(m[1])
        if uid in qline:aline[uid]=i
    for url,(ids,ss) in sorted(filtered.items()):
        spans=g.spans(ss);urls.append(url)
        ordered.append(('train',ids,dict(sentence_texts=ss,participants=list(spans)),tuple(spans.values())))
    gt,c,_=reference(root,'train',ordered);parts={};counters={}
    for url,(_,ids,row,_),tapes in zip(urls,ordered,gt,strict=True):
        topic,locator=topics[url]
        assert topic.replace('_',' ') in g.SAFE
        targets=[{e:[list(pair)for pair in sorted(items)]for e,items in sorted(step.items())}for step in tapes]
        refs=dict(url=locator,ids=ids,question_lines=[qline[x]for x in ids],answer_lines=[aline[x]for x in ids])
        parts.setdefault(topic,[]).append(g.dump(dict(**row,locations=targets,source=refs)))
        counters.setdefault(topic,Counter()).update(pages=1,steps=len(ids),slots=len(row['participants']),
                    targets=sum(len(t)for t in targets),alternatives=sum(len(x)for step in targets for x in step.values()))
    count=sum(counters.values(),Counter())
    assert (count['pages'],count['steps'],count['targets'],count['alternatives'])==(246,1213,1894,2370)
    dest.mkdir(mode=0o700)
    info=dict(origin=g.BASE+'data/gold/train/',revision=g.REV,question='id_question_metadata.jsonl',answer='id_answers_metadata.jsonl',
              dimensions=count,parts={},script=g.sha(Path(__file__).read_bytes()))
    for topic,rows in sorted(parts.items()):
        name=topic+'.jsonl'
        info['parts'][name]=dict(**g.write(dest/name,b''.join(rows)),**counters[topic])
    g.write(dest/'train_manifest.json',g.dump(info))
    return info
if __name__=='__main__':
    os.umask(0o077);p=argparse.ArgumentParser()
    p.add_argument('source',type=Path);p.add_argument('dest',type=Path)
    arg=p.parse_args();print(json.dumps(prepare_training(arg.source,arg.dest)))
