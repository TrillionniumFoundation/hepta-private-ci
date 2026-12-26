"""Three pure fake-writer cases; no numerical kernel or real failure injection."""
from ledger_store import write_all
class FakeWriter:
    def __init__(self,plan):
        self.plan=plan;self.calls=[];self.accepted=bytearray()
    def write(self,data):
        item=self.plan[len(self.calls)]
        self.calls.append({"requested_hex":bytes(data).hex(),"planned_return":item})
        if item=="exception":
            raise OSError("declared fake write failure")
        n=min(item,len(data))
        if n>0:self.accepted.extend(bytes(data[:n]))
        return n
def verify_raw_writes(store):
    fixtures=[
      ("partial",[2,1,3],None,6,3),
      ("zero",[2,0],"OSError",2,2),
      ("exception",[2,"exception"],"OSError",2,2)]
    rows=[]
    for label,plan,wanted,prefix,calls in fixtures:
        writer=FakeWriter(plan);progress=[];returned=None;error=None
        try:returned=write_all(writer,b"abcdef",progress.append)
        except Exception as exc:error={"class":type(exc).__name__,"message":str(exc)}
        row={"case":label,"input_hex":b"abcdef".hex(),"plan":plan,
             "calls":writer.calls,"accepted_hex":bytes(writer.accepted).hex(),
             "progress":progress,"returned":returned,"error":error,
             "expected_exception":wanted,"expected_prefix_bytes":prefix,
             "expected_calls":calls,"scientific_kernel_calls":0}
        store.json("raw_write_qualification/"+label+".json",row)
        rows.append(row)
        if (None if error is None else error["class"])!=wanted:
            raise AssertionError("write-all fixture exception: "+label)
        if len(writer.calls)!=calls or bytes(writer.accepted)!=b"abcdef"[:prefix]:
            raise AssertionError("write-all fixture exact prefix: "+label)
        if sum(progress)!=prefix or (returned==6)!=(wanted is None):
            raise AssertionError("write-all fixture progress: "+label)
    return {"status":"passed","cases":rows,"case_count":3,
            "virtual_write_attempts":sum(len(x["calls"]) for x in rows),
            "virtual_accepted_bytes":sum(len(bytes.fromhex(x["accepted_hex"])) for x in rows),
            "scientific_kernel_calls":0,
            "scope":"Pure fake writers; no OS short-write or disk-failure experiment."}
