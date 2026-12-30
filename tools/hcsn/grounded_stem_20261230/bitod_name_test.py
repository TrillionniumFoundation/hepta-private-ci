"""Private-dialogue-free tests for the deterministic name extractor."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bitod_name import name_of


class NameTest(unittest.TestCase):
    def test_null(self):
        self.assertIsNone(name_of([], "yes", "restaurant"))
        self.assertIsNone(name_of([], "我想预订酒店", "hotel"))
        self.assertIsNone(name_of([], "请预订一家叫青梧的餐厅", None))

    def test_unresolved_alternatives(self):
        h = [["SYSTEM","Should I book Quiet Harbor Hotel or Copper Finch Hotel?"]]
        self.assertIsNone(name_of(h,"Yes","hotel"))

    def test_en_confirmation(self):
        h = [["SYSTEM","I recommend Copper Finch."],
             ["USER","A table for three."],
             ["SYSTEM","Do you want to book Copper Finch restaurant for 3 people?"]]
        self.assertEqual(name_of(h, "Yes", "restaurant"), "Copper Finch")

    def test_chinese_context(self):
        h = [["SYSTEM","为您推荐碧山居酒店。"],["USER","一间就好。"],
             ["SYSTEM","您将预订碧山居酒店宾馆的1间房间。"]]
        self.assertEqual(name_of(h, "好", "hotel"), "碧山居酒店")

    def test_punctuation(self):
        h = [["SYSTEM","I recommend Fig & Clay."],["USER","Great."],
             ["SYSTEM","Reserve a table at Fig & Clay for three?"]]
        self.assertEqual(name_of(h, "Yes", "restaurant"), "Fig & Clay")

    def test_old_to_new_service(self):
        h = [["SYSTEM","I recommend Copper Finch restaurant."],["USER","Book it."],
             ["SYSTEM","I recommend Quiet Harbor Hotel."],["USER","A room please."],
             ["SYSTEM","Two nights at the Quiet Harbor Hotel for 2 guests?"]]
        self.assertEqual(name_of(h, "Yes", "hotel"), "Quiet Harbor Hotel")


if __name__ == "__main__":
    unittest.main()
