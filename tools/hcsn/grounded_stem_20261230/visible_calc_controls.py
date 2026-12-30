"""Synthetic print-fault fixtures. Contents come only from the four accepted proposals."""
from contextlib import contextmanager
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from visible_calc import add,attr,convert,design,layout_for,NS,require,tag,visible_rows
from booking_desk_office import read_xml

NUMBER='urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0'


def typed_time(rows):
    NS['number']=NUMBER
    ET.register_namespace('number',NUMBER)
    tree=ET.fromstring(design(rows))
    styles=tree.find('office:automatic-styles',NS)
    fmt=add(styles,'number:time-style',**{'style:name':'timefmt'})
    add(fmt,'number:hours',**{'number:style':'long'})
    add(fmt,'number:text').text=':'
    add(fmt,'number:minutes',**{'number:style':'long'})
    clock=add(styles,'style:style',**{'style:name':'typedclock','style:family':'table-cell',
                                        'style:data-style-name':'timefmt'})
    add(clock,'style:table-cell-properties',**{'fo:border':'0.24mm solid #80949D',
         'style:vertical-align':'middle','fo:background-color':'#FFFFFF','fo:wrap-option':'no-wrap'})
    add(clock,'style:text-properties',**{'fo:font-size':'12pt','style:font-name':'DejaVu Sans'})
    col=styles.find("style:style[@style:name='c4']/style:table-column-properties",NS)
    col.set(tag('style','column-width'),'9mm')
    content=tree.findall('./office:body/office:spreadsheet/table:table/table:table-row',NS)
    cell=content[1].findall('table:table-cell',NS)[4]
    h,m=map(int,rows[1][4].split(':'))
    cell.set(tag('office','value-type'),'time')
    cell.set(tag('office','time-value'),f'PT{h}H{m}M0S')
    cell.set(tag('table','style-name'),'typedclock')
    return ET.tostring(tree,encoding='utf-8',xml_declaration=True)


def stored_clock(ods,rows):
    with ZipFile(ods) as z:
        tree=ET.fromstring(z.read('content.xml'))
    content=tree.findall('./office:body/office:spreadsheet/table:table/table:table-row',NS)
    cell=content[1].findall('table:table-cell',NS)[4]
    require(cell.get(tag('office','value-type'))=='time','typed value')
    actual=cell.get(tag('office','time-value'),'')
    v=re.fullmatch(r'PT([0-9]+)H([0-9]+)M(?:0+S)?',actual)
    require(v is not None,'clock representation '+actual)
    value='%02d:%02d'%tuple(map(int,v.groups()))
    # Normalize just the verified typed clock in memory, for comparison with the text-only reference.
    cell.set(tag('office','value-type'),'string')
    cell.find('text:p',NS).text=value
    return read_xml(ET.tostring(tree))


@contextmanager
def overflow():
    rows=visible_rows('synthetic')
    with TemporaryDirectory(prefix='visible-calc-') as d:
        root=Path(d)
        source=root/'new.fods'
        target=root/'drafts.ods'
        final=root/'drafts.pdf'
        source.write_bytes(typed_time(rows))
        first=convert(root,source,target)
        actual=stored_clock(target,rows)
        second=convert(root,target,final)
        yield final,layout_for(len(rows)),actual,rows,(first,second)
