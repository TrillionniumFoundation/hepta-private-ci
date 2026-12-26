"""An ordered endpoint. All read timestamps are taken *after* validating the field."""
from time import perf_counter_ns
from ..direct_flight.simulator import check
from ..direct_flight_socket.protocol import Link
from ..direct_flight_fused.channel import terminal
from ..direct_flight_ipc.channel import Lane,END,WORD,disclosure,pack

QUERY = WORD.pack(3)


class Joined(Lane):
    def __init__(self, stream, local, remote, merged):
        super().__init__(stream,local,remote)
        self.merged = merged
        self.append = False
        self.markers = {}

    def mark(self,event):
        check(event not in self.markers, "repeated transition")
        self.markers[event] = perf_counter_ns()

    def send(self,raw):
        if not self.append:
            return super().send(raw)
        self.append = False
        self.count[self.phase][0] += len(raw)
        self.count[self.phase][1] += 1
        self.count["audit"][0] += len(QUERY)
        check(not self.local and self.phase in ("support","close"), "invalid carrier")
        Link.send(self, raw+QUERY if self.phase == "support" else QUERY+raw)

    def announce(self,seq,mask,bids):
        if seq == 144 and not self.local:
            self.mark("reply_start")
            self.append = self.merged
        super().announce(seq,mask,bids)

    def install(self,seq,head):
        out = super().install(seq,head)
        if seq == 144 and self.local:
            self.mark("reply_read")
        return out

    def finish(self,interrupt=False):
        if self.merged and self.local:
            self.ledger.require(self.ledger.summary() == [144,144,144,0,0])
            check(self.read(2) == QUERY,"inquiry")
            self.mark("request_read")
        else:
            super().finish(interrupt)
            if not self.local:
                self.mark("terminal_read")

    def disclose(self,mode,directory,notices,hidden):
        if self.local:
            if not self.merged:
                check(self.read(2) == QUERY, "combined inquiry")
                self.mark("request_read")
            data = pack(3,mode,notices,hidden,directory)
            self.mark("report_start")
            if self.merged:
                self.count["finish"] = [len(END),1]
                self.count["audit"][0] += len(data)
                Link.send(self,END+data)
            else:
                self.write("audit",data)
            check(self.read(2) == QUERY,"audit receipt")
            self.mark("ack_read")
        else:
            if not self.merged:
                self.write("audit",QUERY)
            report = disclosure(self.read,mode,directory)
            self.mark("report_read")
            if not self.merged:
                self.write("audit",QUERY)
            return report

    def close(self,context):
        if not self.local:
            self.append = self.merged
        result = super().close(context)
        if not self.local:
            self.mark("close_read")
        return result
