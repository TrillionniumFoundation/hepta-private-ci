from contextlib import contextmanager
import socket
from unittest import TestCase
from ..direct_flight_ipc.test_ipc import tight,blank,put
from ..direct_flight_ipc.channel import END
from ..direct_flight_socket.protocol import encode
from ..direct_flight_carry.codec import encode as frame
from ..direct_flight_short.codec import Directory, encode as disclosure
from ..direct_flight_fused.channel import Ledger
from .link import Joined,QUERY
from .verify import intervals,compare
from .workers import launch

TAG = bytes(32)
DIRECTORY = Directory({})


@contextmanager
def lane(peer, incoming):
    a,b = socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM)
    try:
        ch = Joined(a,int(peer),int(not peer),True)
        b.sendall(incoming)
        b.shutdown(socket.SHUT_WR)
        yield ch,b
    finally:
        a.close()
        b.close()


class Join(TestCase):
    def test_before_query(self):
        with lane(True,frame(144,0,{})) as (ch,_):
            ch.ledger = Ledger(False,144,144,143,143)
            ch.install(144,ch.read(1))
            with self.assertRaises(EOFError):
                ch.finish()
            self.assertIn("reply_read",ch.markers)
            self.assertNotIn("request_read",ch.markers)
            self.assertEqual(ch.stats["sent"],0)

    def test_before_full_report(self):
        payload = disclosure(3,"context",[(12,3,1000)],[],DIRECTORY)
        for suffix in (b"",payload[:1],payload[:-1],END+payload):
            with lane(False,END+suffix) as (ch,_):
                ch.ledger = Ledger(True,144,144,144,143)
                ch.finish()
                self.assertEqual(ch.ledger.confirmed,144)
                with self.assertRaises((EOFError,ValueError)):
                    ch.disclose("context",DIRECTORY,None,None)
                self.assertNotIn("report_read",ch.markers)
                self.assertEqual(ch.stats["sent"],0)

    def test_before_close(self):
        header = encode(6,0,1,TAG,0,None)
        for suffix in (b"",header[:-1],QUERY+header):
            with lane(True,QUERY+QUERY+suffix) as (ch,_):
                ch.ledger = Ledger(False,144,144,144,144)
                ch.finish()
                ch.disclose("context",DIRECTORY,[],[])
                self.assertIn("ack_read",ch.markers)
                with self.assertRaises((EOFError,ValueError)):
                    ch.close(TAG)
                self.assertEqual(ch.stats["sent"],3)  # END and an empty report

    def test_missing_final(self):
        for receipt in (b"",b"x"*39):
            with lane(False,receipt) as (ch,_):
                with self.assertRaises((EOFError,ValueError)):
                    ch.close(TAG)
                self.assertNotIn("close_read",ch.markers)

    def test_final_event(self):
        data = blank()
        data[1].proposals[143] = {3:7}
        put(data,575,7,3)
        prior,_ = launch(data,"joint",False,False)
        joined,_ = launch(data,"joint",False,True)
        self.assertEqual(compare(prior,joined,"joint")["sales"],1)
        self.assertEqual(joined[0]["receipts"][0][0],4607)
        intervals(prior,False)
        intervals(joined,True)

    def test_replay(self):
        data = tight()
        for profile in ("absolute","joint","unlimited","deny","incremental"):
            before,_ = launch(data,profile,False,False)
            after,_ = launch(data,profile,True,True)
            self.assertEqual(compare(before,after,profile)["sales"],0 if profile == "deny" else 7)
            self.assertEqual(len(intervals(after,True)),7)
