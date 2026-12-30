"""Read the actual PDF with MuPDF and Poppler. Does not open a workbook or any tickets."""
from collections import defaultdict
from hashlib import sha256
import json
import math
import re
import subprocess
from xml.etree import ElementTree as ET

import fitz
import numpy as np


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def raster(pdf):
    # No image writing or modification. The system renderer sends a grayscale page over stdout.
    result=subprocess.run(['/usr/bin/pdftoppm','-gray','-singlefile','-r','216',str(pdf)],
                          capture_output=True,check=True,timeout=45)
    head=re.match(rb'P5\n(\d+) (\d+)\n255\n',result.stdout)
    require(head,'Poppler pixels')
    w,h=map(int,head.groups())
    return np.frombuffer(result.stdout,dtype=np.uint8,offset=head.end()).reshape((h,w))


def poppler_words(pdf):
    raw=subprocess.run(['/usr/bin/pdftotext','-bbox',str(pdf),'-'],capture_output=True,check=True,timeout=40).stdout
    document=ET.fromstring(raw)
    pages=document.findall('.//{*}page')
    require(len(pages)==1,'page count')
    return [(tuple(float(word.get(k)) for k in ('xMin','yMin','xMax','yMax')),word.text or '')
            for word in pages[0].findall('{*}word')]


def identity(rows):
    return sha256(json.dumps(rows,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def audit(pdf,layout,rows):
    cells=layout['cells']
    n=len(rows)
    require(len(cells)==n and all(len(r)==8 for r in rows),'matrix shape')
    findings=defaultdict(set)
    words=defaultdict(list)
    letters=defaultdict(list)
    def locate(rect):
        x,y=(rect[0]+rect[2])/2,(rect[1]+rect[3])/2
        for i,r in enumerate(cells):
            if r[0][1]<=y<r[0][3]:
                for j,b in enumerate(r):
                    if b[0]<=x<b[2]:
                        return i,j
        return None
    def mark(name,k):
        findings[name].add('-' if k is None else str(k[0])+','+str(k[1]))
    for bounds,text in poppler_words(pdf):
        k=locate(bounds)
        if k is None:
            mark('foreign_text',None)
        else:
            words[k].append((bounds[0],text))
    observed_hashes=0
    with fitz.open(pdf) as doc:
        require(len(doc)==1 and doc.metadata['creator']=='Calc','expected one Calc print page')
        p=doc[0]
        expected_dims=(layout['width'],layout['height'])
        require(max(abs(a-b) for a,b in zip((p.rect.width,p.rect.height),expected_dims))<0.15,'paper')
        xs=[]
        ys=[]
        for item in p.get_drawings():
            if item['type']!='s':
                continue
            rect=item['rect']
            if rect.width<0.05 and rect.height>50:
                xs.append(rect.x0)
            if rect.height<0.05 and rect.width>500:
                ys.append(rect.y0)
        wanted_x=[b[0] for b in cells[0]]+[cells[0][-1][2]]
        wanted_y=[r[0][1] for r in cells]+[cells[-1][0][3]]
        grid=max([min((abs(a-b) for b in actual),default=1000.0)
                  for actual,target in ((xs,wanted_x),(ys,wanted_y)) for a in target])
        if grid>0.65 or len(set(xs))!=9 or len(set(ys))!=n+1:
            mark('grid',None)
        for span in p.get_texttrace():
            for code,gid,origin,rect in span['chars']:
                ch=chr(code)
                if ch=='#':
                    observed_hashes+=1
                k=locate(rect)
                if k is None:
                    if not ch.isspace():
                        mark('foreign_text',None)
                    continue
                if not ch.isspace():
                    x0,y0,x1,y1=cells[k[0]][k[1]]
                    room=min(rect[0]-x0,rect[1]-y0,x1-rect[2],y1-rect[3])
                    if room<1.0:
                        mark('edge',k)
                    if span['type']!=0 or span['opacity']<0.95 or span['size']<8:
                        mark('text_mode_or_size',k)
                    if gid<=0 or code in (0xfffd,0x25a1):
                        mark('glyph',k)
                    if ch=='#':
                        mark('hash',k)
                letters[k].append((origin[0],ch,rect))
    page=raster(pdf)
    scale=3
    pop=[]
    mup=[]
    ink_min=1e9
    marks=0
    for i,row in enumerate(rows):
        p_line=[]
        m_line=[]
        for j,target in enumerate(row):
            key=i,j
            poptext=' '.join(x[1] for x in sorted(words[key]))
            glyphs=sorted(letters[key],key=lambda x:x[0])
            mutext=''.join(x[1] for x in glyphs)
            p_line.append(poptext)
            m_line.append(mutext)
            if poptext!=target:
                mark('poppler',key)
            if mutext!=target:
                mark('mupdf',key)
            left,top,right,bottom=cells[i][j]
            area=page[math.ceil((top+2)*scale):int((bottom-2)*scale),
                      math.ceil((left+2)*scale):int((right-2)*scale)]
            # All non-border background pixels in the unmodified template are close to the median.
            gray=int(np.median(area))
            def ink(sample):
                return int(np.count_nonzero(sample < gray-55 if gray>=128 else sample > gray+55))
            if ink(area)<5:
                mark('blank_render',key)
            previous=None
            for x,ch,rect in glyphs:
                if ch.isspace():
                    continue
                marks+=1
                if previous is not None and previous[2]-rect[0]>0.35*(rect[2]-rect[0]):
                    mark('overlap',key)
                previous=rect
                a,b,c,d=rect
                sample=page[max(0,math.floor(b*scale)):math.ceil(d*scale),
                            max(0,math.floor(a*scale)):math.ceil(c*scale)]
                count=ink(sample)
                ink_min=min(ink_min,count)
                if count<3:
                    mark('weak_render',key)
        pop.append(p_line)
        mup.append(m_line)
    return dict(pass_visible=not findings,grid_deviation_pt=round(grid,3),width_px=int(page.shape[1]),
                height_px=int(page.shape[0]),pages=1,cells=len(rows)*8,body_cells=(len(rows)-1)*8,
                slots=(len(rows)-1)*7,nonspace_glyphs=marks,minimum_glyph_ink=int(ink_min),
                expected_cells=identity(rows),poppler_cells=identity(pop),mupdf_cells=identity(mup),
                hash_characters=observed_hashes,issues={k:sorted(v) for k,v in sorted(findings.items())})
