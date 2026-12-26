from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from ..direct_flight_socket.protocol import ACK,HEADER
from .opening import trial,MODES
from .run import bill,AMOUNTS


class Setup(TestCase):
    def test_levels(self):
        with ThreadPoolExecutor(max_workers=1) as executor:
            for balance in AMOUNTS:
                for drop in (True,False):
                    all_modes = {}
                    for mode in MODES:
                        item,time,reads = trial(executor,0,mode,balance,drop)
                        self.assertEqual(item["wire"],[HEADER.size+(mode=="append"),1,
                                                       ACK.size+(mode=="append"),1])
                        self.assertEqual(len(time),7)
                        self.assertTrue(all(q>=1+(mode=="append") for q in reads))
                        all_modes[mode] = item["state"]
                    self.assertEqual(all_modes["name"],all_modes["append"])
                    self.assertEqual(all_modes["name"][0],balance>=11)
                    self.assertEqual(all_modes["name"][1],balance<11)
                    self.assertEqual(all_modes["name"][3],24 if balance>=11 and not drop else 0)
                    self.assertEqual(all_modes["plain"][0],0)

    def test_interrupted(self):
        with ThreadPoolExecutor(max_workers=1) as executor:
            for issue in ("different","missing"):
                item,elapsed,reads = trial(executor,1,"name",11,False,issue)
                self.assertEqual(item["wire"],[HEADER.size,1,0,0])
                self.assertEqual(bill(item["wire"]),HEADER.size+8)
                self.assertIsNone(item["state"])
