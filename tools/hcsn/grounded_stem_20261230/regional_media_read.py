"""Read only rendered pixels first. The optional archive binding is a separate check."""
from functools import lru_cache
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

HOSTS = 'a3735922ea848c571d03288cd015ae0376e355ade140b5d447c504e69e4ae5c1'
REGIONS = ('AF','AS','EU','NA','OC','SA')
TEXT = ('AF   Africa','AS   Asia','EU   Europe','NA   North America','OC   Oceania','SA   South America')
BLUE, SNOW, JADE = (22,49,70), (255,255,255), (0,85,73)
MINT, OCEAN = (151,231,207), (20,103,90)
MASKS = (63,6,91,79,102,109,125,7,127,111)
CENTERS = ((10,2),(18,8),(18,23),(10,30),(2,23),(2,8),(10,16))
RECTS = ((2,0,18,4),(16,2,20,15),(16,17,20,30),(2,28,18,32),
         (0,17,4,30),(0,2,4,15),(2,14,18,18))
VERSION = ('Before','Saved','Restored')


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


@lru_cache(maxsize=12)
def face(px):
    return ImageFont.load_default(size=px)


@lru_cache(maxsize=1)
def label_bank():
    known = {}
    for key, name in zip(REGIONS,TEXT):
        tile = Image.new('RGB',(264,75),SNOW)
        ImageDraw.Draw(tile).text((15,38),name,font=face(22),anchor='lm',fill=BLUE)
        known[tile.tobytes()] = key
    check(len(known) == 6,'ambiguous labels')
    return known


def read_number(src, ref, x, y, width, ink):
    # Occupancy of the seven stroke centres, independently of the sender.
    digits = ''
    for i in range(width):
        left = x+25*i
        pattern = sum((src.getpixel((left+a,y+b)) == ink) << j
                      for j,(a,b) in enumerate(CENTERS))
        if pattern == 0:
            check(not digits,'gap')
            continue
        check(pattern in MASKS,'unrecognised digit')
        digits += str(MASKS.index(pattern))
        for bit,(l,t,r,b) in enumerate(RECTS):
            if pattern & (1 << bit):
                ref.paste(ink,(left+l,y+t,left+r,y+b))
    check(digits and digits[0] != '0','blank or leading zero')
    return int(digits)


def read_panel(im):
    # Reconstruct the complete visible raster, including captions and untouched background.
    active = [i for i,x in enumerate((760,916,1072),1) if im.getpixel((x,37)) == MINT]
    check(len(active)==1,'ambiguous stage')
    step = active[0]
    left,right = ((420,558),(558,696),(696,834))[step-1]
    ref = Image.new('RGB',(1248,824),(242,246,248))
    ref.paste(BLUE,(0,0,1248,108))
    def text(at,label,px,fill,anchor='lm',bold=0):
        ImageDraw.Draw(ref).text(at,label,font=face(px),fill=fill,anchor=anchor,stroke_width=bold)
    text((46,38),'REGIONAL INVENTORY',34,SNOW,bold=1)
    text((47,79),'City allocations across six regions',19,(199,225,232))
    for j,x in enumerate((748,904,1060),1):
        on = j == step
        ref.paste(MINT if on else (41,72,93),(x,32,x+144,76))
        text((x+72,54),VERSION[j-1],20,JADE if on else SNOW,'mm',int(on))
    ref.paste((220,231,237),(40,132,1208,190))
    ref.paste(OCEAN,(left,132,right,190))
    text((55,161),'Region',21,BLUE)
    for j,x in enumerate((362,489,627,765)):
        text((x,161),('Cities',*VERSION)[j],21,SNOW if j == step else BLUE,'mm')
    text((1020,161),'Units added at save',21,BLUE,'mm')
    labels, columns = [], [[] for _ in range(step+1)]
    for y in (228,304,380,456,532,608,684):
        total = y == 684
        if total:
            ref.paste(BLUE,(40,646,1208,722))
            text((55,y),'Total',22,SNOW,bold=1)
        else:
            ref.paste(SNOW,(40,y-38,1208,y+37))
            ref.paste((227,244,239),(left,y-38,right,y+37))
            ref.paste((220,231,237),(40,y+37,1208,y+38))
            tile = im.crop((40,y-38,304,y+37))
            label = label_bank().get(tile.tobytes())
            check(label is not None,'label pixels')
            labels.append(label)
            ref.paste(tile,(40,y-38))
        for j,x in enumerate((340,454,592,730)):
            if j > step:
                ref.paste((151,172,183),(x+25,y-2,x+45,y+2))
                continue
            ink = SNOW if total else JADE if j == step else BLUE
            value = read_number(im,ref,x,y-16,3 if j else 2,ink)
            columns[j].append(value)
        ref.paste((66,96,116) if total else (224,233,238),(890,y-8,1150,y+8))
        if step >= 2:
            width = columns[2][-1]-columns[1][-1]
            check(0 < width <= 260,'bar range')
            ref.paste(MINT if total else OCEAN,(890,y-8,890+width,y+8))
    text((48,758),'Each city adds ten units. Bars share a scale from 0 to 260 units.',19,(66,95,113))
    text((48,790),'Local replay only. The final column shows stock after undo.',19,(66,95,113))
    check(ref.tobytes() == im.tobytes(),'visible content differs')
    check(tuple(labels) == REGIONS,'order')
    for values in columns:
        check(sum(values[:6]) == values[6],'total')
    check(columns[0][-1] == 26 and columns[1][:6] == [100]*6,'input quantities')
    if step >= 2:
        check(all(x+10*y == z for x,y,z in zip(columns[1],columns[0],columns[2])),'allocation')
    if step == 3:
        check(columns[1] == columns[3],'undo')
    return step,labels,[a[:6] for a in columns]


def frames(blob, n):
    check(type(blob) is bytes and 0 < len(blob) <= 1048576,'payload size')
    check(blob.endswith(b'\x00\x00\x00\x00IEND\xaeB\x60\x82'),'missing PNG end')
    with Image.open(BytesIO(blob),formats=['PNG']) as source:
        check(source.size == (1248,824) and source.n_frames == n,'format')
        if n == 3:
            check(source.info.get('loop') == 0 and not source.info.get('default_image',False),'loop')
        for t in range(n):
            source.seek(t)
            source.load()
            check(source.mode in ('RGB','RGBA'),'mode')
            if source.mode == 'RGBA':
                check(source.getchannel('A').getextrema() == (255,255),'alpha')
            if n == 3:
                check(source.info.get('duration') == 1600 and source.info.get('blend') == 0 and
                      source.info.get('disposal') == 0,'frame control')
            rgb = source.convert('RGB')
            yield read_panel(rgb),sha(rgb.tobytes())


def decode(still,movie):
    ((num,names,values),final), = frames(still,1)
    check(num == 3,'summary')
    for i,((stage,who,prefix),digest) in enumerate(frames(movie,3),1):
        check(stage == i and who == names and prefix == values[:i+1],'cross-frame mismatch')
        check(stage != 3 or digest == final,'last frame')
    counts,before,saved,restored = values
    rows = [[name,x,y] for name,x,y in zip(names,before,saved,strict=True)]
    plan = sha(json.dumps(rows,separators=(',',':')).encode('ascii'))
    return dict(regions=names,counts=counts,before=before,saved=saved,restored=restored,plan=plan)


def bind(data, trusted):
    check(sha(trusted) == HOSTS,'archive')
    records = json.loads(trusted)
    d,a = (records[k]['reply'] for k in ('desktop','android'))
    check(records['desktop']['exit'] == records['android']['exit'] == 0,'host failure')
    check(d['plan'] == a['plan'] == data['plan'],'wrong plan')
    check(d['request'] == [list(r) for r in zip(data['regions'],data['before'],data['saved'],strict=True)],
          'wrong request')
    check(a['digests'] == [d['before'],d['saved'],d['inverse']] and d['before'] == d['inverse']
          and a['inverse_bytes'] is True,'host restoration')
    check(d['sums'] == a['sums'] == [sum(data[k]) for k in ('before','saved','restored')],'host totals')


def main():
    check(len(sys.argv) == 3,'usage: regional_media_read.py DIR regional_hosts.json')
    folder = Path(sys.argv[1])
    packets = [(folder/f'receipt.{k}').read_bytes() for k in ('png','apng')]
    data = decode(*packets)
    bind(data,Path(sys.argv[2]).read_bytes())
    print(json.dumps(dict(verified=True,frames=3,visible_numbers=91,
                          sha256=[sha(x) for x in packets],record=data),sort_keys=True))


if __name__ == '__main__':
    main()
