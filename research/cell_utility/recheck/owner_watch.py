"""Build local variants of two pinned modules, leaving upstream files unchanged."""
from pathlib import Path
from hashlib import sha256
from owner_fit import check

STOP = """
            if len(seen)==count:
                with torch.no_grad():
                    scores = self(x)
                    checks += 1
                    if len(self.config.outputs)==1:
                        exact = torch.equal((scores.sigmoid()>=.5).long(),y["bits"].long())
                    else:
                        probs = scores.reshape(count,4,7).softmax(2)
                        exact = torch.equal(probs.argmax(2),torch.stack([y[f"op{i}"] for i in range(4)],1))
                    if exact:
                        steps = iteration+1
                        break
"""


def variant():
    def one(src,old,new):
        check(src.count(old)==1,"upstream edit location")
        return src.replace(old,new)
    source = Path("tensor_cell.py").read_bytes()
    entry = Path("train_native_inventory.py").read_bytes()
    check(sha256(source).hexdigest()=="2421dc985a74b7b4edb80029a2b486d599ab8cf4409263e894aeb15878c289b4","cell")
    check(sha256(entry).hexdigest()=="e67a987d0f720cadb4bbaf2f1a4d0d07cfb2b2afc5160c9c675daab59f2afd21","trainer")
    code = one(source.decode(),"for _ in range(steps):","checks = 0\n        for iteration in range(steps):")
    code = one(code,"            optimizer.step()","            optimizer.step()"+STOP)
    code = one(code,'"diagnostic_forward_rows": 2 * count','"diagnostic_forward_rows": (2+checks) * count')
    code = one(code,'"memory-adapter.training.v1"','"research-observe-all-rows.v1"')
    trainer = one(entry.decode(),"from tensor_cell import","from watched_cell import")
    trainer = one(trainer,'with_name("tensor_cell.py")','with_name("watched_cell.py")')
    oracle = one(entry.decode(),"steps=600","steps=budget")
    oracle = one(oracle,'def train(input_file, output, kind="semantic"):',
                 'def train(input_file, output, kind, budget):')
    for name,text in (("watched_cell.py",code),("watched_adam.py",trainer),("oracle_adam.py",oracle)):
        with Path(name).open("x") as f:
            f.write(text)
