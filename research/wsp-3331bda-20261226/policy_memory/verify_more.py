"""Repeat post-confirmation tests. One process and one BLAS thread."""
from memory import HERE,json
from replay import without_timing
import refinement,closure,reserve

if __name__=="__main__":
    for module in (refinement,closure,reserve):
        test=module.__name__
        previous=json.loads((HERE/(test+".json")).read_bytes())
        repeat=json.loads(json.dumps(module.run()))
        assert without_timing(repeat)==without_timing(previous),test
        print(test,"OK",flush=True)
