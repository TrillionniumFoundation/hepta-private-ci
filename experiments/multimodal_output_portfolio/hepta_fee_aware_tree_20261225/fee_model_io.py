"""Strict tree artifacts with exact hexadecimal binary64 thresholds."""
import json
from pathlib import Path
from fee_dependencies import sha, write_json
from fee_tree import MAX_DEPTH, MIN_LEAF, Node, Tree, validate


def save(path, tree, binding):
    validate(tree)
    value = {'schema': 'hepta.fee-aware-tree.model.v1', 'kind': tree.kind,
             'fit_rows': tree.fit_rows, 'max_depth': MAX_DEPTH, 'min_leaf': MIN_LEAF,
             'binding': binding,
             'nodes': [{'feature': n.feature, 'threshold_f64_hex': n.threshold.hex(),
                        'left': n.left, 'right': n.right, 'route': n.route, 'fit_count': n.fit_count}
                       for n in tree.nodes]}
    write_json(path, value)
    return {'file': Path(path).name, 'sha256': sha(path), 'kind': tree.kind, 'binding': binding}


def load(path, record, binding):
    if (set(record) != {'file', 'sha256', 'kind', 'binding'} or record['binding'] != binding
            or Path(path).name != record['file'] or sha(path) != record['sha256']):
        raise ValueError('Tree bytes, filename or expected binding differ')
    value = json.loads(Path(path).read_text())
    if (set(value) != {'schema', 'kind', 'fit_rows', 'max_depth', 'min_leaf', 'binding', 'nodes'}
            or value['schema'] != 'hepta.fee-aware-tree.model.v1'
            or value['max_depth'] != MAX_DEPTH or value['min_leaf'] != MIN_LEAF
            or type(value['max_depth']) is not int or type(value['min_leaf']) is not int
            or value['binding'] != binding or value['kind'] != record['kind']
            or not isinstance(value['nodes'], list)):
        raise ValueError('Tree artifact layout or profile differs')
    nodes = []
    for item in value['nodes']:
        if (not isinstance(item, dict) or set(item) !=
                {'feature', 'threshold_f64_hex', 'left', 'right', 'route', 'fit_count'}
                or not isinstance(item['threshold_f64_hex'], str)):
            raise ValueError('Invalid serialized node layout')
        threshold = float.fromhex(item['threshold_f64_hex'])
        if threshold.hex() != item['threshold_f64_hex']:
            raise ValueError('Threshold lacks its canonical binary64 spelling')
        nodes.append(Node(item['feature'], threshold, item['left'], item['right'],
                          item['route'], item['fit_count']))
    tree = Tree(value['kind'], tuple(nodes), value['fit_rows'])
    validate(tree)
    return tree
