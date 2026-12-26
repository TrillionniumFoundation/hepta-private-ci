from unittest import TestCase
from .gates import Gates,MODES
from .registry import Request,controls,mask,scope_table,unique


def entry(i,name="Bee"):
    return Request(i,name+" sits","{} sits",name,"place",7,9)


class Rules(TestCase):
    def setUp(self):
        self.text = {"{} sits":["place"],"{} moved":["place","date"],
                     "to {}":["place"],"{} left":["date"],"{} sits on":["time"],
                     "Who went to {}":["name"]}
        self.table = scope_table(self.text)
        self.bank = Gates([entry(0),entry(1,"Crow")],self.table)

    def test_membership(self):
        self.assertEqual(self.bank.predict("BEE sits"),dict.fromkeys(MODES,0))
        self.assertEqual(self.bank.predict("This is the destination. To Crow")["strict"],1)
        self.assertEqual(self.bank.predict("Bee left")["subject"],0)
        self.assertEqual(self.bank.predict("Bee left")["member"],-1)
        self.assertEqual(self.bank.predict("Bee moved")["strict"],-1)
        self.assertEqual(self.bank.predict("Bee moved")["member"],0)
        self.assertEqual(self.bank.predict("Who went to Bee")["strict"],-1)

    def test_refuse(self):
        for text in ("beef sits","Bee and Crow","Bee Bee","BeeCROW",""):
            self.assertEqual(self.bank.predict(text),dict.fromkeys(MODES,-1))
        ambiguous = Gates([entry(0),entry(1)],self.table)
        self.assertEqual(ambiguous.predict("Bee sits"),dict.fromkeys(MODES,-1))

    def test_unique(self):
        bank = [entry(4,"New York"),entry(1,"new york"),entry(8)]
        first = list(unique(bank,"0"))
        self.assertEqual(len(first),2)
        self.assertEqual(first,list(unique(reversed(bank),"0")))
        self.assertEqual(mask("X: {}"),mask("x :{}"))

    def test_controls(self):
        a,b = controls(self.text,self.table,entry(0),"1")
        self.assertEqual(a,"Bee sits on")
        self.assertNotEqual(b,a)
        self.assertNotIn(b,("Bee sits","Bee moved","to Bee"))
