"""Read only names and sizes in the already known R13/R16 source archives."""
import collections,hashlib,json,re,sys,time
from pathlib import Path

def main():
    cfg=json.load(sys.stdin);cache=Path(cfg['cache']);work=cache.parent
    roots={cache}
    for prefix in ['wsp-r13-*','wsp-r16-*']:
        roots.update(p for p in work.glob(prefix)if p.is_dir()and not p.is_symlink())
    pattern=re.compile(r'^(\d{4}-\d{2}-\d{2})-(\d{2})\.bi5$')
    seen=set();groups=collections.defaultdict(list);unparsed=[];visited=0;started=time.monotonic()
    for root in sorted(roots):
        for path in root.rglob('*.bi5'):
            visited+=1;assert visited<=50000,'BOUNDED_INVENTORY_LIMIT'
            if path.is_symlink()or not path.is_file():continue
            if any(p.startswith('.')for p in path.relative_to(root).parts):continue
            if path in seen:continue
            seen.add(path);match=pattern.fullmatch(path.name)
            if not match:
                unparsed.append(str(path.relative_to(work)));continue
            date,hour=match.group(1),int(match.group(2));assert 0<=hour<=23
            groups[path.parent].append((date,hour,path.stat().st_size,path.name))
    archives=[];complete_later=[]
    for folder,entries in sorted(groups.items()):
        dates=collections.defaultdict(list)
        for date,hour,size,name in entries:dates[date].append((hour,size))
        later=[]
        for date,items in sorted(dates.items()):
            if date<=cfg['max_used_F_date']:continue
            hours=sorted({h for h,s in items});nonempty=sorted({h for h,s in items if s>0})
            item=dict(date=date,hours_present=hours,nonempty_hours=nonempty,
                      complete_24_nonempty_hour_filenames=nonempty==list(range(24)),
                      total_bytes=sum(s for h,s in items))
            later.append(item)
            if item['complete_24_nonempty_hour_filenames']:
                complete_later.append(dict(archive=str(folder.relative_to(work)),date=date))
        fingerprint=hashlib.sha256(json.dumps(sorted(entries),separators=(',',':')).encode()).hexdigest()
        archives.append(dict(archive=str(folder.relative_to(work)),hour_files=len(entries),
            earliest_date=min(dates),latest_date=max(dates),later_dates=later,
            filename_size_inventory_sha256=fingerprint))
    result=dict(schema='hepta.wsp.later-archive-filename-inventory.v1',
        max_used_F_date=cfg['max_used_F_date'],roots=[p.name for p in sorted(roots)],
        scope='Only existing named R13/R16 archive roots; names and stat sizes only. No quote bytes, labels, tokens, or future feature values read.',
        quote_or_label_contents_read=False,unparsed_hour_file_count=len(unparsed),
        unparsed_name_examples=unparsed[:20],archives=archives,
        complete_later_filename_coverage=complete_later,
        completeness_meaning='All 24 distinct hour filenames have nonzero byte size; this does not prove decoding, market activity, quote quality, or independent outcomes.',
        seconds=time.monotonic()-started)
    out=Path(cfg['output']);assert not out.exists();out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)
if __name__=='__main__':main()

