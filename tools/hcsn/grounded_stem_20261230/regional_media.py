"""Render one audited six-region inventory history. No model or evidence files imported."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

NAMES = ['AF', 'AS', 'EU', 'NA', 'OC', 'SA']
LABELS = ['Africa', 'Asia', 'Europe', 'North America', 'Oceania', 'South America']
PHASES = ['Before', 'Saved', 'Restored']
FIELDS = ['counts', 'before', 'saved', 'restored']
NAVY, WHITE, MUTED = '#163146', '#ffffff', '#425f71'
TEAL, GREEN, FAINT = '#14675a', '#005549', '#e3f4ef'
CENTRES = (362, 489, 627, 765)
STROKES = dict(zip('abcdefg', ((2,0,16,4), (16,2,4,13), (16,17,4,13), (2,28,16,4),
                              (0,17,4,13), (0,2,4,13), (2,14,16,4))))
ON = ('abcdef', 'bc', 'abdeg', 'abcdg', 'bcfg', 'acdfg', 'acdefg', 'abc', 'abcdefg', 'abcdfg')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(items):
    require(len(dict(items)) == len(items), 'duplicate field')
    return dict(items)


def binding(data):
    xs = [data[k] for k in ('regions','before','saved')]
    return sha(json.dumps(list(zip(*xs, strict=True)), separators=(',',':')).encode('ascii'))


def validate(data):
    require(type(data) is dict and set(data) == {'regions','plan',*FIELDS}, 'fields')
    require(data['regions'] == NAMES, 'region order')
    for field in FIELDS:
        v = data[field]
        require(type(v) is list and len(v) == 6 and all(type(n) is int for n in v), 'six integers')
    counts = data['counts']
    require(min(counts) >= 1 and sum(counts) == 26, 'city coverage')
    require(data['before'] == data['restored'] == [100]*6, 'inverse')
    require(data['saved'] == [100+10*n for n in counts], 'region quantities')
    require(data['plan'] == binding(data), 'plan')


@lru_cache(maxsize=10)
def font(size):
    return ImageFont.load_default(size=size)


def frame(data, stage):
    require(type(stage) is int and 1 <= stage <= 3, 'stage')
    art = Image.new('RGB', (1248,824), '#f2f6f8')
    pen = ImageDraw.Draw(art)

    def box(x,y,w,h,fill):
        pen.rectangle((x,y,x+w-1,y+h-1),fill=fill)

    def title(x,y,words,size,color=WHITE,center=False,bold=False):
        pen.text((x,y),words,font=font(size),fill=color,anchor='mm' if center else 'lm',
                 stroke_width=int(bold))

    def digits(mid,y,v,width,color):
        x = mid-(width*25-5)//2
        for char in str(v).rjust(width):
            if char != ' ':
                for side in ON[int(char)]:
                    dx,dy,w,h = STROKES[side]
                    box(x+dx,y-16+dy,w,h,color)
            x += 25

    box(0,0,1248,108,NAVY)
    title(46,38,'REGIONAL INVENTORY',34,bold=True)
    title(47,79,'City allocations across six regions',19,'#c7e1e8')
    for i, label in enumerate(PHASES,1):
        x = 748+156*(i-1)
        active = i == stage
        box(x,32,144,44,'#97e7cf' if active else '#29485d')
        title(x+72,54,label,20,GREEN if active else WHITE,True,active)

    left = 420+138*(stage-1)
    box(40,132,1168,58,'#dce7ed')
    box(left,132,138,58,TEAL)
    title(55,161,'Region',21,NAVY)
    for col, word in enumerate(['Cities']+PHASES):
        title(CENTRES[col],161,word,21,WHITE if col == stage else NAVY,True)
    title(1020,161,'Units added at save',21,NAVY,True)
    for row in range(7):
        y = 190+76*row
        mid = y+38
        total = row == 6
        box(40,y,1168,76,NAVY if total else WHITE)
        if not total:
            box(left,y,138,76,FAINT)
            box(40,y+75,1168,1,'#dce7ed')
        label = 'Total' if total else NAMES[row]+'   '+LABELS[row]
        title(55,mid,label,22,WHITE if total else NAVY,bold=total)
        values = [sum(data[k]) if total else data[k][row] for k in FIELDS]
        for col in range(4):
            if col <= stage:
                ink = WHITE if total else GREEN if col == stage else NAVY
                digits(CENTRES[col],mid,values[col],3 if col else 2,ink)
            else:
                box(CENTRES[col]-10,mid-2,20,4,'#97acb7')
        box(890,mid-8,260,16,'#426074' if total else '#e0e9ee')
        if stage >= 2:
            box(890,mid-8,values[2]-values[1],16,'#97e7cf' if total else TEAL)
    title(48,758,'Each city adds ten units. Bars share a scale from 0 to 260 units.',19,MUTED)
    title(48,790,'Local replay only. The final column shows stock after undo.',19,MUTED)
    return art


def encode(frames):
    still, motion = BytesIO(), BytesIO()
    frames[-1].save(still,format='PNG',compress_level=8)
    frames[0].save(motion,format='PNG',save_all=True,append_images=frames[1:],
                   duration=1600,loop=0,disposal=0,blend=0,compress_level=8)
    return still.getvalue(),motion.getvalue()


def render(data):
    validate(data)
    return encode([frame(data,i) for i in range(1,4)])


def main():
    require(len(sys.argv) == 2, 'usage: regional_media.py NEW_DIR < model.json')
    raw = sys.stdin.buffer.read(4097)
    require(len(raw) <= 4096, 'input length')
    data = json.loads(raw.decode('ascii'),object_pairs_hook=unique)
    png, apng = render(data)
    folder = Path(sys.argv[1])
    folder.mkdir(mode=0o700, exist_ok=False)
    report = dict(plan=data['plan'], files={})
    for suffix, packet in [('png',png),('apng',apng)]:
        name = 'receipt.'+suffix
        with (folder/name).open('xb') as f:
            f.write(packet)
        report['files'][name] = dict(bytes=len(packet),sha256=sha(packet))
    print(json.dumps(report,sort_keys=True))


if __name__ == '__main__':
    main()
