"""Separated training and selection on the fixed 512 + 256 prefix."""
from pathlib import Path
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from readout_model import reference,train,validate


def view(folder,name):
    pins = read(HERE/"energy_views.json")["pins"]
    file = Path(folder)/name
    check(digest(file.read_bytes())==pins[name],"energy view")
    return read(file)


def predict(mode,folder,abi,libs=None,model_path=None):
    oracle = reference(abi)
    if mode=="fit":
        return train(view(folder,"train.json"),view(folder,"train_y.json"),oracle)
    check(mode=="select","unknown stage")
    model = read(model_path)
    report = validate(libs,model,view(folder,"valid.json"),view(folder,"valid_y.json"),oracle)
    return dict(model=digest(encode(model)),**report)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(predict(*sys.argv[1:])))
