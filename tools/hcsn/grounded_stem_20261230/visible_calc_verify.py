"""Check scope, content digests, regular thresholds and six deliberately broken exports."""
from copy import deepcopy
import json
from pathlib import Path
import sys

EXPECTED={'synthetic':('bad981d019a287edafc39f2cd4307900d344809942a89b032293301458ec01ec',4,206),
          'next':('fb7e830dbd4341f3bebb3bfe78852ad4e5ebe35318e20496453fc17bef022057',10,380)}
MODES=['regular','regular','invisible','narrow','overflow','clipped','collapsed','swap']


def need(value,reason):
    if not value:
        raise ValueError(reason)


def verify(t):
    need(t['schema']=='visible.calc.v1' and t['internal_media_removed'] is True and
         t['provenance']=='sealed proposals only' and t['rendering']=='Poppler 216 dpi grayscale','scope')
    items=t['results']
    need([x['mode'] for x in items]==MODES,'denominator')
    for i,r in enumerate(items):
        case='next' if i==1 else 'synthetic'
        digest,count,nonspace=EXPECTED[case]
        need(r['case']==case and r['expected_cells']==digest,'case')
        need(r['pages']==1 and (r['width_px'],r['height_px'])==(2526,1786)
             and r['cells']==(count+1)*8 and r['body_cells']==count*8 and r['slots']==count*7,'print shape')
        mode=r['mode']
        issues=r['issues']
        need(r['workbook_ok'] is (mode!='swap') and (r['stored_cells']==digest)==r['workbook_ok'],'ODS check')
        for engine in ('poppler','mupdf'):
            clean=r[engine+'_cells']==digest
            need(clean==(engine not in issues) and clean==(mode in ('regular','invisible')),'text detector')
        need(r['complete'] is (mode=='regular') and r['pass_visible'] is (not issues)
             and r['pass_visible']==r['complete'],'release')
        if mode=='regular':
            need(0<=r['grid_deviation_pt']<=0.65 and r['minimum_glyph_ink']>=3 and
                 r['hash_characters']==0 and r['nonspace_glyphs']==nonspace,'visible threshold')
        elif mode=='invisible':
            need(issues=={'blank_render':['1,2'],'weak_render':['1,2']} and
                 r['minimum_glyph_ink']==0,'contrast control')
        elif mode=='overflow':
            need('hash' in issues and r['hash_characters']>=2,'hash overflow')
        elif mode=='collapsed':
            need('grid' in issues and len(issues['blank_render'])>=8,'hidden row')
        elif mode=='clipped':
            need('grid' in issues and ('edge' in issues or 'overlap' in issues),'cropped text')
        elif mode=='narrow':
            need('grid' in issues and len(issues['poppler'])>=1,'narrowed field')
        else:
            need(len(issues['mupdf'])==len(issues['poppler'])==16,'wrong row')
    return dict(books=2,approved_rows=14,body_cells=112,slots=98,including_headers=128,
                nonspace_glyphs=586,rendered_negative_controls=6,unchanged_slot_values_under_fault=5,
                rendered_hashes_in_typed_time=items[4]['hash_characters'],
                max_grid_deviation_pt=max(r['grid_deviation_pt'] for r in items[:2]),
                least_ink_pixels=min(r['minimum_glyph_ink'] for r in items[:2]))


def main():
    t=json.loads(Path(sys.argv[1]).read_bytes())
    out=verify(t)
    mutations=[(0,'stored_cells','bad'),(1,'body_cells',0),(0,'slots',27),(0,'minimum_glyph_ink',0),
               (1,'mupdf_cells','bad'),(1,'poppler_cells','bad'),(1,'grid_deviation_pt',1.2),
               (2,'issues',{}),(4,'hash_characters',0),(5,'complete',True),(7,'workbook_ok',True)]
    n=0
    for index,key,value in mutations:
        bad=deepcopy(t)
        bad['results'][index][key]=value
        try:
            verify(bad)
        except ValueError:
            n+=1
    need(n==len(mutations),'tamper check')
    print(json.dumps(dict(out,rejected_mutations=n),sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    main()
