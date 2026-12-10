from pathlib import Path
import json

roots = [
    Path('/home/qian-qi/.cache/huggingface/hub/models--Qwen--Qwen3-0.6B'),
    Path('/home/qian-qi/.local/share/hepta-cell-audit-043f/real-encoder-closure-v1/rog-v5/assets'),
    Path('/home/qian-qi/.local/share/hepta-cell-audit-043f/real-encoder-closure-v1/rog-v5/venv/bin/python'),
]
rows = []
for path in roots:
    row = {'path': str(path), 'exists': path.exists(), 'is_dir': path.is_dir()}
    if path.is_dir():
        row['children'] = [item.name for item in list(path.iterdir())[:40]]
        if path.name.startswith('models--'):
            row['weights'] = []
            for weight in list(path.glob('snapshots/*/model.safetensors'))[:20]:
                row['weights'].append({'path': str(weight), 'bytes': weight.stat().st_size,
                                       'is_symlink': weight.is_symlink()})
    rows.append(row)
print(json.dumps(rows))
