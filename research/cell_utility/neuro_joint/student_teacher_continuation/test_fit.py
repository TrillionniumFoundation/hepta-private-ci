from unittest import TestCase
from . import fit as f


class Steps(TestCase):
    def test_summaries(self):
        rows=[]
        for caps in ((455,459,461,461),(449,450,453,454),(477,477,477,477)):
            limits={tag:dict(cap=c,original=[(8+int(c<477))*f.G]*2)
                    for tag,c in zip(f.TAGS,caps,strict=True)}
            rows.append(dict(limits=limits))
        result=f.annotate(rows)
        self.assertEqual(result["fail_original"],{label:2 for label in f.TAGS})
        self.assertEqual(result["benefits"]["rate"],dict(more=2,largest=4,total=5))
        self.assertEqual(result["benefits"]["exact"],dict(more=1,largest=1,total=1))
