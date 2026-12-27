"""One-way preselection lock built from actual CPU metadata qualification."""
import argparse
from pathlib import Path
from cpu_normal import admit_environment_actual
from cpu_environment import source_gate
from gpu_io import canonical, descriptor, need, parse, stable, write


def policy(source, source_sha):
    source = Path(source)
    plan = parse(stable(source / 'CPU_PLAN.json', 65536))
    assets = parse(stable(source / 'ASSET_REQUIREMENT.json', 65536))
    return {'schema': 'ndu.modal4.cpu-encoder-lock.v1', 'locked': True,
            'backend': 'desktop-cpu-f32', 'source_manifest_sha256': source_sha,
            'preparation_plan_identity': None, 'model_freeze_identity': plan['model_freeze_identity'],
            'environment_requirement': descriptor(stable(source / 'ENVIRONMENT_REQUIREMENT.json', 65536)),
            'historical_cpu_runtime_lock': descriptor(stable(source / 'RUNTIME_LOCK.original.json', 65536)),
            'model_api': descriptor(stable(source / 'MODEL_API.original.json', 1 << 20)),
            'model_revision': 'f9972ac22e696a105c482202646979e33e4b5a1e', 'model_assets': assets['assets'],
            'processing_contract': {'model': 'EmbeddingGemma2Model', 'parameter_count': 744371488,
                'device': 'cpu', 'parameter_dtype': 'torch.float32', 'attention': 'eager',
                'modal_order': ['text', 'image', 'audio', 'video'], 'fresh_forwards': 28,
                'batch_size': 1, 'truncation': False, 'max_tokens': 1024,
                'pool': 'attention-mask mean then L2 normalization', 'vector_width': 768,
                'output': 'raw768 then unit768 little-endian F32', 'norm_tolerance': 1e-5,
                'training': False, 'autocast': False, 'targets': 0, 'new_media_reads': 0,
                'image_processor': 'transformers.models.gemma4.image_processing_gemma4.Gemma4ImageProcessor',
                'scope': 'Original CPU processor/model/pooling semantics, new seven-by-four cardinality and durable admission'},
            'resource_contract': plan, 'selector_has_not_run': False, 'seven_video_inputs_included': False,
            'selection_preserved_from_original_plan': True,
            'original_preselection_lock': parse(stable(source / 'RECOVERY_PROFILE.json',1<<20))['original_preselection_lock'],
            'runtime_recovery_profile': descriptor(stable(source / 'RECOVERY_PROFILE.json',1<<20)),
            'old_cloud_ledger_unchanged': True, 'no_claim_of_CPU_GPU_bitwise_equality': True}


def validate_lock(lock, source, source_sha):
    expected = policy(source, source_sha)
    need(set(lock) == set(expected) | {'environment_actual', 'environment_admission'}, 'Exact CPU lock fields')
    need(all(lock[k] == v for k, v in expected.items()), 'Fixed CPU policy and one-way preselection lock')
    actual = admit_environment_actual(lock['environment_actual'], source, source_sha)
    need(lock['environment_admission'] == actual, 'Actual complete metadata qualification, not an observed-only flag')
    return actual


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--source-manifest-sha256', required=True)
    p.add_argument('--environment-actual', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args(); source = Path(__file__).resolve().parent
    source_gate(source, a.source_manifest_sha256)
    actual = parse(stable(Path(a.environment_actual), 1 << 20))
    proof = admit_environment_actual(actual, source, a.source_manifest_sha256)
    lock = {**policy(source, a.source_manifest_sha256), 'environment_actual': actual, 'environment_admission': proof}
    result = write(Path(a.output), canonical(lock))
    print(__import__('json').dumps({'passed': True, 'encoder_lock': result, 'model_loads': 0}, sort_keys=True))


if __name__ == '__main__': main()
