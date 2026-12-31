"""Create exactly two local spreadsheet templates, with data and references but no cache answers."""
from pathlib import Path
import zipfile
from xml.sax.saxutils import escape,quoteattr

MIME='application/vnd.oasis.opendocument.spreadsheet'
MANIFEST=f'''<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"
 manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="{MIME}"/>
 <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
 </manifest:manifest>'''
START='''<office:document-content
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 office:version="1.2">'''
WIDTH=(1.6,1.8,1.8,1.8,1.7,1.9,1.6,1.7,2.1,2.3,2.3,2.0,2.4)
HEAD=('Item','Day 1','Day 2','Day 3','Days','Stock','Rule','Step','Last day','Planned','Recheck','Add','Status')


def styles():
    base=['<office:automatic-styles>']
    for i,w in enumerate(WIDTH):
        base.append(f'<style:style style:name="c{i}" style:family="table-column">'
                    f'<style:table-column-properties style:column-width="{w}cm"/></style:style>')
    for name,h in [('big',1.28),('normal',.87),('gap',.32)]:
        base.append(f'<style:style style:name="{name}" style:family="table-row">'
                    f'<style:table-row-properties style:row-height="{h}cm" '
                    f'style:use-optimal-row-height="false"/></style:style>')
    def cell(key,bg,fg,size=10,align='center',bold=False):
        weight='bold' if bold else 'normal'
        base.append(f'''<style:style style:name="{key}" style:family="table-cell">
        <style:table-cell-properties fo:background-color="#{bg}" fo:padding="0.11cm"
        style:vertical-align="middle" fo:border-bottom="0.025cm solid #ffffff"/>
        <style:paragraph-properties fo:text-align="{align}"/>
        <style:text-properties fo:font-size="{size}pt" fo:color="#{fg}" fo:font-weight="{weight}"/>
        </style:style>''')
    cell('title','142E46','FFFFFF',17,'start',True)
    cell('subtitle','224966','F0FCFF',10,'start')
    cell('header','335473','FFFFFF',9,bold=True)
    cell('inputs','F1F5F9','152D42')
    cell('item','DCE7F0','193F5A',bold=True)
    cell('edit','FFF2D8','81540F',bold=True)
    cell('model','E7F3FE','164F89')
    cell('live','E4F5F2','0D6159',bold=True)
    cell('green','126A63','FFFFFF',bold=True)
    cell('sum','163D57','FFFFFF',11,bold=True)
    cell('note','EEF5F7','26465B',10,'start')
    return ''.join(base)+'</office:automatic-styles>'


def cell(v,s='inputs',span=1,formula=None):
    val=f'office:value-type="float" office:value="{v}"' if type(v) is int else 'office:value-type="string"'
    f=' table:formula='+quoteattr('of:='+formula) if formula else ''
    cover=f' table:number-columns-spanned="{span}"' if span>1 else ''
    tail='<table:covered-table-cell/>'*(span-1)
    return (f'<table:table-cell table:style-name="{s}" {val}{f}{cover}>'
            f'<text:p>{escape(str(v))}</text:p></table:table-cell>'+tail)


def row(cells,h='normal'):
    return f'<table:table-row table:style-name="{h}">'+''.join(cells)+'</table:table-row>'


def formulas(i):
    b,c,d,e,f,g,h,last,total,k,l=(f'[.{col}{i}]' for col in 'BCDEFGHIJKL')
    ap=f'{g}="AP"'
    n=f'IF({ap};{e}*(2*{b}+({e}-1)*({c}-{b}))/2;{b}*(({c}/{b})^{e}-1)/({c}/{b}-1))'
    conditions=[f'{k}={total}',f'{f}>=0',f'{f}<=9998',f'INT({f})={f}',
        f'IF({ap};AND({d}-{c}={h};{c}-{b}={h};{last}={b}+{h}*({e}-1));'
        f'AND({d}={c}*{h};{c}={b}*{h};{last}={b}*{h}^({e}-1)))']
    add='IFERROR(IF(AND('+';'.join(conditions)+f');MAX(0;{k}-{f});9999);9999)'
    status=f'IF({l}=9999;"REVIEW";IF({l}>0;"ADD";"READY"))'
    return f'ROUND({n};0)',add,status


def create(path,plans,lot):
    name=('INDIGO','FERN')[lot-1]
    sheet=[START,styles(),'<office:body><office:spreadsheet>',
           '<table:table table:name="Paper study">']
    sheet.extend(f'<table:table-column table:style-name="c{i}"/>' for i in range(13))
    sheet.append(row([cell('  PAPER LAB     /     '+name+'     •     Supply forecast','title',13)],'big'))
    sheet.append(row([cell('  Paper sheets per design    /    Observations in grey, stock in gold, forecasts in blue and live checks in green.','subtitle',13)]))
    sheet.append(row([cell('',span=13)],'gap'))
    sheet.append(row([cell(v,'header') for v in HEAD]))
    for i,p in enumerate(plans,5):
        raw=[cell(v,'item' if j==0 else 'edit' if j==5 else 'inputs') for j,v in enumerate(p.row)]
        pred=[cell(v,'model') for v in (p.kind,p.rate,p.end,p.total)]
        k,l,m=formulas(i)
        live=[cell(0,'live',formula=k),cell(0,'live',formula=l),cell('PENDING','live',formula=m)]
        sheet.append(row(raw+pred+live))
    sheet.append(row([cell('LOT TOTAL','sum',9),cell(0,'sum',formula='SUM([.J5:.J10])'),
                      cell(0,'sum',formula='SUM([.K5:.K10])'),
                      cell(0,'green',formula='IF(MAX([.L5:.L10])=9999;9999;SUM([.L5:.L10]))'),
                      cell('SHEETS','green')]))
    sheet.append(row([cell('',span=13)],'gap'))
    sheet.append(row([cell('  AP adds the step daily. GP multiplies by it. Forecasts include all days, starting at day 1.','note',13)]))
    sheet.append(row([cell('  Edit the gold Stock column for a what-if test. If a row shows REVIEW or 9999, undo the edit before using totals.','note',13)]))
    sheet.append('</table:table></office:spreadsheet></office:body></office:document-content>')
    with zipfile.ZipFile(Path(path),'x') as z:
        for n,data in [('mimetype',MIME),('META-INF/manifest.xml',MANIFEST),('content.xml',''.join(sheet))]:
            z.writestr(zipfile.ZipInfo(n),data.encode(),compress_type=zipfile.ZIP_STORED if n=='mimetype' else zipfile.ZIP_DEFLATED)
