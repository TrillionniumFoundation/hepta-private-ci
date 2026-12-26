from unittest import TestCase
from .guard import certify,clock


class Length(TestCase):
    def test_equal(self):
        x,y = (4,()),(5,())
        read = 2,(x,y,x)
        delay = 1,(x,)
        self.assertTrue(certify(clock(read),clock(delay)))
        self.assertFalse(certify(clock(read),clock(x)))
        self.assertTrue(certify(clock((2,(read,delay,x))),clock((2,(delay,read,x)))))
        self.assertFalse(certify(clock((2,(read,delay,x))),clock((2,(delay,x,read)))))

    def test_nonuniform_suffix(self):
        end = 4,()
        later = 2,(end,(1,(end,)),end)
        deleted = 1,(later,)
        redundant = 2,(later,)*3
        # Same stopping time on every assignment need not imply the same rounded expectation.
        self.assertFalse(certify(clock(deleted),clock(redundant)))
        self.assertTrue(certify(clock(redundant),clock(redundant)))
