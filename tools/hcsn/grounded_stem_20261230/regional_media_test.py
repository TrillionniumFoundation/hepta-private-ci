"""Render, read and challenge real PNG/APNG bytes in memory. Input is already local."""
import copy
from io import BytesIO
import itertools
import json
from pathlib import Path
import sys
from PIL import Image, PngImagePlugin

sys.path.insert(0,str(Path(__file__).resolve().parent))
import regional_media as tx
import regional_media_read as rx


def run(folder, archive):
    still,movie = [(folder/f'receipt.{ext}').read_bytes() for ext in ('png','apng')]
    trusted = archive.read_bytes()
    data = rx.decode(still,movie)
    rx.bind(data,trusted)
    panels = [tx.frame(data,n) for n in (1,2,3)]
    rejected = []
    def refusal(name, operation):
        try:
            operation()
        except (ValueError, OSError, SyntaxError, EOFError):
            rejected.append(name)
            return
        raise AssertionError(name)
    def animation(frames,duration=1600):
        b = BytesIO()
        frames[0].save(b,format='PNG',save_all=True,append_images=frames[1:],
                       duration=duration,loop=0,blend=0,disposal=0)
        return b.getvalue()
    def edited_pixel(x,y):
        pic = panels[-1].copy()
        pic.putpixel((x,y),(254,0,80))
        b = BytesIO()
        pic.save(b,format='PNG')
        return b.getvalue()
    label_pt = next((x,y) for y in range(205,250) for x in range(55,280)
                    if panels[-1].getpixel((x,y)) == rx.BLUE)
    for field,x,y in [('label',*label_pt),('number',610,220),('bar',895,228),('margin',1213,228)]:
        bad = edited_pixel(x,y)
        refusal('pixel_'+field, lambda: rx.decode(bad,movie))
    for name,frames,dur in [('reversed',panels[::-1],1600),('short',panels[1:],1600),
                            ('duration',panels,750)]:
        packet = animation(frames,dur)
        refusal(name, lambda: rx.decode(still,packet))
    refusal('missing_png', lambda: rx.decode(b'',movie))
    refusal('missing_apng', lambda: rx.decode(still,b''))
    refusal('truncated_apng', lambda: rx.decode(still,movie[:-12]))
    refusal('reference_change', lambda: rx.bind(data,trusted+b' '))
    bad_input = dict(data,counts=[True]+data['counts'][1:])
    refusal('type', lambda: tx.render(bad_input))
    # Unrelated textual metadata must not determine the reconstructed record.
    extras = PngImagePlugin.PngInfo()
    extras.add_text('plan','not the actual plan')
    extras.add_text('inventory','[0,0,0,0,0,0]')
    altered = BytesIO()
    panels[-1].save(altered,format='PNG',pnginfo=extras)
    rx.check(rx.decode(altered.getvalue(),movie) == data,'metadata used')
    changed, equal = 0,0
    for i,j in itertools.combinations(range(6),2):
        other = copy.deepcopy(data)
        for field in ('counts','saved'):
            v = other[field]
            v[i],v[j] = v[j],v[i]
        if other == data:
            equal += 1
            continue
        other['plan'] = tx.binding(other)
        rx.check(other['plan'] != data['plan'] and sum(other['saved']) == 860,'control construction')
        pair = tx.render(other)
        # An internally consistent alternate pair must be readable. Only the independent
        # archive distinguishes a coherent substitution from the authorised history.
        recovered = rx.decode(*pair)
        rx.check(recovered == other,'alternate reconstruction')
        refusal('swapped_%d_%d' % (i,j),lambda: rx.bind(recovered,trusted))
        if changed == 0:
            refusal('crossed_channels', lambda: rx.decode(still,pair[1]))
            mixed = animation([panels[0],tx.frame(other,2),panels[-1]])
            refusal('wrong_middle_frame', lambda: rx.decode(still,mixed))
        changed += 1
    rx.check((equal,changed,len(rejected)) == (1,14,28),'coverage')
    return dict(plan=data['plan'],coherent_swaps_read=changed,unchanged_swaps=equal,
                misleading_metadata_ignored=True,rejected=rejected)


if __name__ == '__main__':
    rx.check(len(sys.argv) == 3,'usage: regional_media_test.py DIR regional_hosts.json')
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
