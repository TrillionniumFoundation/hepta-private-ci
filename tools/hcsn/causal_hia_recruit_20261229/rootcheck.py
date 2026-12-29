"""Git tree IDs from non-recursive GitHub tree entries. Reads metadata, never file contents."""
from hashlib import sha1
import json
import re
import sys


def tree_id(entries):
    def item(record):
        mode, path, oid = record
        mode = mode.lstrip('0')
        if (mode not in {'40000', '100644', '100755', '120000', '160000'} or
                not path or '/' in path or '\x00' in path or not re.fullmatch('[0-9a-f]{40}', oid)):
            raise ValueError('invalid tree entry')
        blob = mode.encode('ascii') + b' ' + path.encode('utf-8') + b'\0' + bytes.fromhex(oid)
        return path.encode('utf-8') + (b'/' if mode == '40000' else b''), blob
    parts = sorted(item(row) for row in entries)
    if len({r[1] for r in entries}) != len(entries):
        raise ValueError('duplicate path')
    body = b''.join(entry for _, entry in parts)
    return sha1(b'tree %d\0' % len(body) + body).hexdigest()


if __name__ == '__main__':
    entries = json.load(sys.stdin)
    if isinstance(entries, dict):
        if entries.get('truncated') is not False:
            raise ValueError('incomplete tree')
        print(tree_id([[r['mode'], r['path'], r['sha']] for r in entries['tree']]))
    else:
        print(json.dumps([tree_id(batch) for batch in entries]))
