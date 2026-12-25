"""Read a pinned completed probability closure without rebuilding the model."""
from fractions import Fraction as F
from types import SimpleNamespace
import evidence_decode
import io_tools as io


def primary(folder, protocol, counts):
    layout = io.load(folder / 'CLOSURE_LAYOUT.private.json', protocol['closure_layout'])
    assert layout['all_parts_required'] is True and len(layout['parts']) == 4
    scalars = []
    for ordinal, part in enumerate(layout['parts']):
        first, rows = evidence_decode.slots(io.read(folder / part['file'], part))
        assert first == ordinal * 209 == part['first_row']
        assert part['width'] == 1 and len(rows) == part['rows'] <= 209
        scalars.extend(row[0] for row in rows)
    assert len(scalars) == layout['scalar_count'] == 833
    keys = io.load(folder / 'AUGMENTED_KEYS.private.json', protocol['key_list'])
    program = io.load(folder / 'PROGRAM.private.json', protocol['original_program'])
    nodes = []
    used = []
    for index, (row, original) in enumerate(zip(layout['nodes'], program['nodes'])):
        assert [row['state'], row['fee']] == keys[index]
        assert row['state'] == original['state'] and F(row['fee']) == F(original['fee'])
        assert row['tick'] == original['tick']
        assert row['reachable'] is True
        positive = scalars[row['positive_index']]
        used.append(row['positive_index'])
        edges = {}
        assert set(row['edges']) == set(original['branches'])
        for action, entries in row['edges'].items():
            assert [edge['child'] for edge in entries] == [edge['child'] for edge in original['branches'][action]]
            edges[int(action)] = tuple((scalars[edge['probability_index']], edge['child']) for edge in entries)
            used.extend(edge['probability_index'] for edge in entries)
            counts['reused_primary_probability_edges_loaded'] += len(entries)
        nodes.append(dict(state=row['state'], fee=F(row['fee']), tick=row['tick'], reachable=True,
                          positive=positive, legal=tuple(row['legal']), edges=edges))
        counts['reused_primary_nodes_loaded'] += 1
    assert len(nodes) == len(layout['nodes']) == len(program['nodes']) == len(keys) == 396
    assert sorted(used) == list(range(833))
    return nodes


def archived_secondary(folder, protocol, primary_nodes, counts):
    """Only called after both complete candidate action arrays are durable."""
    import evidence
    world = io.load(folder / 'world.json.gz', protocol['world'])
    ordered = [(node['state'], node['fee']) for node in primary_nodes]
    circuit = SimpleNamespace(ordered=ordered, ids={key: i for i, key in enumerate(ordered)},
        nodes={key: dict(tick=node['tick'], branches={action: () for action in node['edges']})
               for key, node in zip(ordered, primary_nodes)})
    secondary, correction = evidence.independent_closure(circuit, world, counts)
    for original, node in zip(primary_nodes, secondary):
        assert original['legal'] == node['legal']
        assert all([child for _, child in original['edges'][a]] == [child for _, child in node['edges'][a]]
                   for a in original['edges'])
    return secondary, correction
