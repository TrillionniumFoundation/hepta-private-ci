"""Tree identity, structural rejection, and refusal before physical evolution."""
from dataclasses import replace
import json
from unittest.mock import patch
import numpy as np
from fee_dependencies import base, core, q, sha, write_json
from fee_fit import fit
from fee_inference import infer
import fee_model_io
from fee_originals import admit_manifest
from fee_qualification_execution import four_test_tree
from fee_tree import Node, Tree, choose


def check(teacher, folder, binding):
    p, observed, _, _, mean = base.fixture.fixture(teacher)
    tree = Tree('risk', (Node(0, .25, 1, 2, -1, 32), Node(-1, 0., -1, -1, 0, 16),
                         Node(-1, 0., -1, -1, 6, 16)), 32)
    rejected = []

    def reject(name, call):
        try:
            call()
        except (ValueError, TypeError, FloatingPointError):
            rejected.append(name)
        else:
            raise AssertionError('Malformed tree contract accepted: '+name)

    bad_trees = {
        'unknown_kind': replace(tree, kind='oracle'),
        'cycle': replace(tree, nodes=(replace(tree.nodes[0], left=0), *tree.nodes[1:])),
        'shared_child': replace(tree, nodes=(replace(tree.nodes[0], right=1), *tree.nodes[1:])),
        'missing_child': replace(tree, nodes=(replace(tree.nodes[0], right=9), *tree.nodes[1:])),
        'unreachable_node': replace(tree, nodes=tree.nodes+(tree.nodes[1],)),
        'nonfinite_threshold': replace(tree, nodes=(replace(tree.nodes[0], threshold=float('nan')), *tree.nodes[1:])),
        'wrong_feature': replace(tree, nodes=(replace(tree.nodes[0], feature=15), *tree.nodes[1:])),
        'boolean_route': replace(tree, nodes=(tree.nodes[0], replace(tree.nodes[1], route=True), tree.nodes[2])),
        'too_small_leaf': replace(tree, nodes=(tree.nodes[0], replace(tree.nodes[1], fit_count=15), tree.nodes[2])),
        'wrong_root_count': replace(tree, fit_rows=33)}
    deep = list(four_test_tree().nodes)
    deep[-1] = Node(0, -2., 9, 10, -1, 32)
    deep.extend((Node(-1, 0., -1, -1, 0, 16), Node(-1, 0., -1, -1, 6, 16)))
    for index in (0, 2, 4, 6):
        deep[index] = replace(deep[index], fit_count=deep[index].fit_count+16)
    bad_trees['depth_five'] = Tree('risk', tuple(deep), 96)
    with patch.object(q, 'initial_state', side_effect=AssertionError('Physical call before refusal')):
        for name, malformed in bad_trees.items():
            reject(name, lambda malformed=malformed: infer(p, mean, observed, malformed,
                                                          token_uniforms=np.zeros(3)))
        hidden = observed.copy()
        hidden[:, core.MISSING] = .2
        reject('hidden_pixels', lambda: infer(p, mean, hidden, tree, token_uniforms=np.zeros(3)))
        reject('upper_uniform', lambda: infer(p, mean, observed, tree, token_uniforms=np.ones(3)))
        reject('nonfinite_uniform', lambda: infer(p, mean, observed, tree,
                                                token_uniforms=np.array([0., np.nan, 0.])))
        reject('label_control_argument', lambda: infer(p, mean, observed, tree,
                                                       token_uniforms=np.zeros(3), labels=np.zeros(3)))
        reject('target_control_argument', lambda: infer(p, mean, observed, tree,
                                                        token_uniforms=np.zeros(3), targets=np.zeros((3, 64))))
    prephysical = len(rejected)
    z = np.zeros((32, 15))
    reject('nonfinite_visible_feature', lambda: choose(tree, np.full((1, 15), np.nan)))
    reject('f32_visible_feature', lambda: choose(tree, z.astype(np.float32)))
    reject('wrong_target_width', lambda: fit(z, np.zeros((32, 6)), 'risk'))
    reject('invalid_moment_range', lambda: fit(z, np.full((32, 7), 2.), 'risk'))
    reject('fewer_than_min_leaf', lambda: fit(z[:15], np.full((15, 7), .5), 'risk'))
    artifact = folder/'tree_roundtrip.json'
    record = fee_model_io.save(artifact, tree, binding)
    restored = fee_model_io.load(artifact, record, binding)
    if restored != tree or [n.threshold.hex() for n in restored.nodes] != [n.threshold.hex() for n in tree.nodes]:
        raise AssertionError('Tree serialization changed exact model words')
    reject('artifact_digest', lambda: fee_model_io.load(artifact, {**record, 'sha256': '0'*64}, binding))
    reject('artifact_binding', lambda: fee_model_io.load(artifact, record, {'different': True}))
    bad_path = folder/'bad_tree_layout.json'
    raw = json.loads(artifact.read_text())
    raw['nodes'][0]['unrecognized'] = 1
    write_json(bad_path, raw)
    reject('unknown_node_field', lambda: fee_model_io.load(bad_path,
           {**record, 'file': bad_path.name, 'sha256': sha(bad_path)}, binding))
    fake = folder/'manifest_fixture'
    fake.mkdir()
    write_json(fake/'payload.json', {'synthetic': True})
    manifest = {'files': {'payload.json': {'bytes': (fake/'payload.json').stat().st_size,
                                         'sha256': sha(fake/'payload.json')}}}
    write_json(fake/'FILE_MANIFEST.json', manifest)
    digest = sha(fake/'FILE_MANIFEST.json')
    admit_manifest(fake, digest)
    reject('prior_manifest_digest', lambda: admit_manifest(fake, '0'*64))
    write_json(fake/'extra.json', {})
    reject('prior_extra_artifact', lambda: admit_manifest(fake, digest))
    return {'refusals': rejected, 'prephysical_refusals': prephysical,
            'tree_roundtrip_word_exact': True, 'serialization_sha256': sha(artifact),
            'target_and_label_control_arguments_rejected': True, 'real_dataset_reads': 0}
