from math import comb
from unittest import TestCase

from . import direct as d


class TerminalBounds(TestCase):
    def test_previous_false_alarm(self):
        for j,zero,positive in ((17,19435423,868612189),(9,6471618,291282793)):
            n = 512
            total = comb(j+2,2)*comb(n-j+2,2)
            visits = total-zero
            hists = comb(j+2,2)*(n-j+1)
            self.assertGreater(positive,n*visits)
            d.audit(n,j,zero,positive,hists,visits)
            self.assertRaises(ArithmeticError,d.audit,n,j,zero,n*total+1,hists,visits)
            self.assertRaises(ArithmeticError,d.audit,n,j,zero,visits-1,hists,visits)
            self.assertRaises(ArithmeticError,d.audit,n,j,zero,positive,hists,visits+1)
