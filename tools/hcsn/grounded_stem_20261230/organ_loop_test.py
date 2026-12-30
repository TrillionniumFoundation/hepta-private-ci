"""Local fixtures only, independent of the evaluation seed."""
from pathlib import Path
import os
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile
from organ_loop_trial import sheet,Point,MODES


def oracle_file(directory,m,bad=None):
    root=ET.Element('worksheet',xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main')
    content=ET.SubElement(root,'sheetData')
    for i,r in enumerate(m,1):
        row=ET.SubElement(content,'row')
        for col,v in zip('ABCDE',r,strict=True):
            name=col+str(i)
            cell=ET.SubElement(row,'c',r=name)
            if name in sheet.formulae():
                fn=sheet.formulae()[name]
                ET.SubElement(cell,'f').text='1+1' if name=='E2' and bad=='formula' else fn
            ET.SubElement(cell,'v').text='777' if name=='D5' and bad=='value' else str(v)
    if bad=='extra':
        ET.SubElement(row,'c',r='Z99')
    path=directory/('oracle'+str(bad)+'.xlsx')
    with zipfile.ZipFile(path,'x') as z:
        z.writestr('xl/worksheets/sheet1.xml',ET.tostring(root))
    return path


class TestLoop(unittest.TestCase):
    def test_wrong_row_same_total(self):
        with tempfile.TemporaryDirectory() as temp:
            for i in range(6):
                grid,job,decoy=sheet.fixture(Path(temp),i,i,412)
                wanted,row,_=sheet.update(grid,job)
                wrong,_,_=sheet.update(grid,(decoy,*job[1:]))
                self.assertEqual(wanted[7][4],wrong[7][4])
                self.assertNotEqual(wanted[row][4],wrong[row][4])
                self.assertEqual(wrong[row][4],grid[row][4])
                self.assertEqual(len(wanted)*len(wanted[0]),40)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            sheet.fixture(Path(temp),0,1,234)
            with self.assertRaises(ValueError):
                sheet.fixture(Path(temp),0,2,345)

    def test_xml_controls(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            grid,_,_=sheet.fixture(folder,0,1,92)
            self.assertEqual(sheet.verify_xml(oracle_file(folder,grid),grid),10)
            for bad in ('formula','value','extra'):
                with self.assertRaises(ValueError):
                    sheet.verify_xml(oracle_file(folder,grid,bad),grid)

    @unittest.skipUnless(os.getenv('HCSN_WEIGHTS'),'set HCSN_WEIGHTS')
    def test_physical_effect(self):
        with tempfile.TemporaryDirectory() as temp:
            grid,job,decoy=sheet.fixture(Path(temp),0,1,91)
            model=Point(Path(os.environ['HCSN_WEIGHTS']))
            real,_=model.choose(grid,*job[:2])
            wrong,_=model.choose(grid,decoy,job[1])
            zero,info=model.choose(grid,*job[:2],without_head=True)
            missing,other=model.choose(grid,'Missing',job[1])
            self.assertTrue(real>=0 and wrong>=0 and wrong!=real)
            self.assertEqual((zero,info['why']),(-1,'invalid_empty_head'))
            self.assertEqual((missing,other['why']),(-1,'no_match'))


if __name__=='__main__':
    unittest.main()
