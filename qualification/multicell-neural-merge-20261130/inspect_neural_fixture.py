import hashlib
import json
from pathlib import Path
import time

from cell_experiments import coding_sft, data
from cell_experiments.online_v4.test_circuit_bundle import training_task
from cell_experiments.online_v4.test_circuit_bundle_online import fixture_materials


root = Path('/tmp/hepta-experiments-f84b/actual')
root.mkdir(exist_ok=False)
models, graphs, budget = fixture_materials(root / 'materials')
coding_sft.write_new(root / 'INPUTS.json', {
    'scope': 'authored retained 1224-parameter engineering fixture; no user task or generalization claim',
    'models': models,
    'tasks': [training_task(9101, 'train'), training_task(9102, 'keep'), training_task(9103, 'later')],
})
started, cpu = time.perf_counter(), time.process_time()
import torch
import transformers
import peft
observations = {}
for name, manifest in models.items():
    model = coding_sft.load_predictor(manifest, root / 'materials')
    try:
        entries = []
        for index, prompt in enumerate(['train', 'keep', 'later', 'train 1', 'keep 1']):
            record = training_task(9200 + index, prompt)
            prediction = model.predict(record, retain_encoding=True)
            inputs = model.tokenizer(prompt, return_tensors='pt', add_special_tokens=False)
            with torch.no_grad():
                result = model.model(**inputs, output_hidden_states=True)
            entries.append({
                'prompt': prompt, 'prediction': prediction,
                'last_hidden': result.hidden_states[-1][0, -1].tolist(),
                'last_logits': result.logits[0, -1].tolist(),
            })
        parameters = {key: {'shape': list(value.shape), 'sha256': hashlib.sha256(value.detach().cpu().numpy().tobytes()).hexdigest()}
                      for key, value in model.model.named_parameters()}
        observations[name] = {'parameters': parameters, 'rows': entries}
    finally:
        model.close()
coding_sft.write_new(root / 'DIAGNOSTIC.json', {
    'scope': 'development diagnostics, ten neural generations plus ten hidden-state forwards; no holdout',
    'libraries': {'torch': torch.__version__, 'transformers': transformers.__version__, 'peft': peft.__version__},
    'body_wall_seconds': time.perf_counter() - started,
    'body_cpu_seconds': time.process_time() - cpu,
    'observations': observations,
})
print(json.dumps({'status': 'DIAGNOSTIC_COMPLETE', 'answers': {key: [(r['prompt'], r['prediction']['answer']) for r in value['rows']] for key, value in observations.items()}}))
