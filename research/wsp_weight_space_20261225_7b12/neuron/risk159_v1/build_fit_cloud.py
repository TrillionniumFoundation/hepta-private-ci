"""Build one small source plus separately hashed private Gram input, without fitting."""
import base64
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    p = c.load(HERE/'PROTOCOL.json')
    prepared = c.load(HERE/'PREPARATION_RESULT.json')
    assert prepared['completed'] and prepared['counts']['completed_worlds'] == 177
    assert prepared['protocol'] == c.pin(c.read(HERE/'PROTOCOL.json'))
    code = c.read(HERE/'fit_core.py',p['source_files']['fit_core.py'])
    gram_path = Path(p['preparation_output'])/prepared['gram']['file']
    gram = c.read(gram_path,prepared['gram'])
    contract = dict(scientific_protocol=prepared['protocol'],preparation=c.pin(c.read(HERE/'PREPARATION_RESULT.json')),
        gram=c.pin(gram),fit_source=c.pin(code),radius=p['fit']['radius'],ridge=p['fit']['ridge'],
        eta=p['risk']['eta'],steps=4096,learning_rate=.01,labels=['direct159','adam159'],
        template=c.pin(c.read(HERE/'cloud_fit_template.py')))
    prefix = ('CONTRACT = '+repr(contract)+'\nFIT_CORE_B64 = '+repr(base64.b64encode(code).decode())+'\n')
    source = prefix.encode()+c.read(HERE/'cloud_fit_template.py')
    assert len(source) <= 262144
    build = HERE/'cloud_fit_v2'
    build.mkdir(exist_ok=False)
    source_pin = c.save(build,'SOURCE.py',source,binary=True)
    input_pin = c.save(build,'GRAM.private.npz',gram,binary=True)
    (build/'GRAM.private.npz').chmod(0o600)
    receipt = dict(schema='hepta-risk159-cloud-fit-build-v1',scientific_reexecution=False,
        previous_unexecuted_build=c.pin(c.read(HERE/'cloud_fit_v1/BUILD_RECEIPT.json')),
        change='interrupted Adam reports unknown point count with preserved [0,4096] bound',
        source=source_pin,input=input_pin,contract=contract,
        artifacts=['FIT_EVIDENCE.zip','SUMMARY.json'],
        input_name='GRAM.private.npz',expected_input_relative_path='../inputs/GRAM.private.npz',
        recommended_resource_profile='private-ml-cpu600-as16g-art96m-v1',
        dependency_installs=0,model_forwards=0,gradient_updates=0,new_worlds=0)
    c.save(build,'BUILD_RECEIPT.json',receipt)
    print(c.encoded(receipt).decode())


if __name__ == '__main__':
    main()
