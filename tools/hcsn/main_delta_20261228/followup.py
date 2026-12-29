"""Check the read-only observations against the pinned delta; no remote access."""
import argparse
import json
from pathlib import Path
from inventory import HEAD, MISSING, check, read, identity


def local_scan(delta, tree):
    row = delta['files']
    check(delta['head'] == HEAD and len(row) == len({x['path'] for x in row}) == 127, 'delta')
    def verified(item):
        f = tree/item['path']
        check(identity(f) == item['new'], item['path'])
        return f
    target = read(verified(row[11]))['independent_review']
    check(target['path'] == MISSING, 'unexpected review path')
    mentions, size, by_hash, by_name = [], [], [], []
    title = Path(MISSING).name
    for item in row:
        b = verified(item).read_bytes()
        name_hits = b.count(title.encode())
        sha_hits = b.count(target['sha256'].encode())
        path = item['path']
        if name_hits or sha_hits:
            mentions.append(dict(path=path, filename_mentions=name_hits, sha256_mentions=sha_hits))
        if len(b) == target['bytes']:
            size.append(path)
        if item['new']['sha256'] == target['sha256']:
            by_hash.append(path)
        if Path(path).name.casefold() == title.casefold():
            by_name.append(path)
    return dict(target=target, examined_paths=len(row), same_size=size, same_sha256=by_hash,
                same_filename_casefold=by_name, mentions=mentions)


def verify(delta, tree, followup):
    observed = followup['github_read_only']
    scan = local_scan(delta, tree)
    check(scan == followup['pinned_files'], 'pinned content scan drift')
    check(not scan['same_sha256'] and not scan['same_filename_casefold'], 'review candidate found')
    check(delta['repository'] == observed['repository'] and delta['head'] == observed['baseline'],
          'repository or head mismatch')
    check(observed['main_final_reverse_compare_base'] == HEAD and len(observed['main_compares']) == 3
          and observed['main_list_heads'] == [HEAD, HEAD], 'mainline pins')
    for row in observed['main_compares']:
        check(row['merge_base'] == HEAD and row['base'] == HEAD and row['head'] == 'main'
              and row['status'] == 'identical' and row['ahead'] == row['behind'] == row['files'] == 0,
              'later main delta requires a fresh check')
    refs = observed['reads_by_ref']
    check(all(refs.get(ref) == 404 for ref in [HEAD, 'main', delta['commits'][-2]['head']]),
          'path status')
    check(len({b['head'] for b in observed['branch_samples']}) == 4, 'sampling scope')
    for branch in observed['branch_samples']:
        check(refs.get(branch['head']) == 404 and branch['base'] == HEAD, 'branch path status')
    # The known references were missed. Negative code searches cannot prove absence.
    check(len(scan['mentions']) == 2 and observed['code_search_counts'][Path(MISSING).stem] == 0
          and observed['code_search_counts'][scan['target']['sha256']] == 0, 'index comparison')
    return dict(content_scan='reproduced', recorded_remote_observations='internally consistent only',
                missing_review_authenticated=False, remote_calls_by_this_script=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('research', type=Path)
    parser.add_argument('tree', type=Path)
    args = parser.parse_args()
    result = verify(read(args.research/'CHANGESET.json'), args.tree, read(args.research/'FOLLOWUP.json'))
    print(json.dumps(result, sort_keys=True))
