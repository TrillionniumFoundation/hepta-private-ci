"""Both previously exposed conditional laws are declared planning inputs here."""
from fractions import Fraction as F
import input_contract
import io_tools as io


def load(folder, input_pins, old_protocol, counts):
    for name, pin in input_pins.items():
        io.read(folder / name, pin)
        counts['input_files_hash_verified'] += 1
    program = io.load(folder / 'PROGRAM.private.json', old_protocol['original_program'])
    assert F(program['eta']) == F(84307385024375687, 72057594037927936)
    # PROGRAM.cost is a parameter-group ID; exact research c is fixed by PROTOCOL.
    assert program['schema'] == 'hepta-factored-value-program-v1'
    assert type(program['cost']) is int and program['cost'] == 6
    assert program['groups'][program['cost']] == {
        'kind': 'cost', 'offset': 6534, 'scalars': 1, 'shape': [1]}
    assert program['scale'] == 1 << 48
    assert program['deadline_tick'] == 6 and program['dimensions'] == 33
    assert program['original_E6_weights_changed'] is False
    primary = input_contract.primary(folder, old_protocol, counts)
    # This new protocol deliberately supersedes the OLD evaluation-only usage.
    # The secondary word law is already exposed and is a planning input now.
    secondary, correction = input_contract.archived_secondary(folder, old_protocol, primary, counts)
    assert len(primary) == len(secondary) == 396
    for index, (left, right) in enumerate(zip(primary, secondary)):
        assert (left['state'], left['fee'], left['tick'], left['legal']) == (
                right['state'], right['fee'], right['tick'], right['legal'])
        for node in (left, right):
            assert node['reachable'] is True
            assert type(node['fee']) is F and 0 <= node['fee'] <= 2
            assert type(node['positive']) is F and 0 <= node['positive'] <= 1
            assert type(node['tick']) is int and 0 <= node['tick'] <= 6
            assert tuple(sorted({0, 4, 5} | set(node['edges']))) == tuple(sorted(node['legal']))
            assert set(node['edges']) <= {1, 2, 3}
            if node['tick'] == 6:
                assert not node['edges']
            for action, rows in node['edges'].items():
                assert 1 <= len(rows) <= 3
                assert len({child for _, child in rows}) == len(rows)
                assert sum((p for p, _ in rows), F(0)) == 1
                for probability, child in rows:
                    assert type(probability) is F and 0 <= probability <= 1
                    assert type(child) is int and index < child < 396
                    successor = primary[child]
                    assert successor['tick'] == node['tick'] + 1
                    assert successor['fee'] >= node['fee']
        assert set(left['edges']) == set(right['edges'])
        for action in left['edges']:
            assert [child for _, child in left['edges'][action]] == [
                child for _, child in right['edges'][action]]
        counts['paired_control_nodes_validated'] += 1
    assert primary[0]['state'] == primary[0]['tick'] == primary[0]['fee'] == 0
    assert primary[66]['state'] == 63 and primary[66]['tick'] == 4
    prefix = (0, 2, 9, 23, 66)
    for index, child in zip(prefix, prefix[1:]):
        for nodes in (primary, secondary):
            assert nodes[index]['edges'][1] == ((F(1), child),)
            counts['deterministic_prefix_edges_checked'] += 1
    return (primary, secondary), correction
