"""Small exact bridge transcript; original low-level create-only I/O is reused."""
import time
from bridge_exact_records import canonical_bytes
from retention import raw_write, json_write, failure

class ExactRecords:
    def __init__(self, store):
        self.store=store
        self.attempted=0
        self.completed=0
        self.bytes=0
        self.rows=[]
        self.errors=[]
    def check(self):
        if time.monotonic()>=self.store.deadline:
            raise TimeoutError("Frozen cooperative bridge deadline")
    def retain(self, value):
        # No deadline check after a computation returns; capture comes first.
        index=self.attempted
        self.attempted+=1
        try:
            raw=canonical_bytes(value)
            if self.attempted>1024 or len(raw)>(1<<20) or self.bytes+len(raw)>(16<<20):
                raise ValueError("Fixed exact-record count/event/byte cap")
            relative="exact_records/%06d.json" % index
            row=raw_write(self.store.root/relative,raw)
            self.bytes+=row["bytes"]
            self.completed+=1
            self.rows.append({"index":index,"path":relative,**row,
                              "stage":value.get("stage") if type(value) is dict else None})
            return row
        except BaseException as error:
            self.errors.append({"index":index,**failure(error)})
            raise
    def close(self):
        body={"schema":"hia.exp-fee-bridge.exact-records.v1",
              "attempted":self.attempted,"completed":self.completed,
              "bytes":self.bytes,"rows":self.rows,"errors":self.errors}
        row=json_write(self.store.root/"EXACT_RECORDS_INDEX.json",body)
        if self.errors or self.attempted!=self.completed:
            raise ValueError("Exact bridge record preservation was incomplete")
        return row
