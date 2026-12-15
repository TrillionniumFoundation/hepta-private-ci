"""Object-prefix partitions for the audit's independently readable tables."""
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

PARTITIONED = {'delta_files.csv.gz': 3, 'source_paths.csv.gz': 0, 'sources.csv.gz': 0}


def encode(header, rows):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode()


def write_table(path, header, rows):
    rows = [list(map(str, row)) for row in rows]
    complete = encode(header, rows)
    if path.name not in PARTITIONED:
        path.write_bytes(gzip.compress(complete, mtime=0))
        return
    key = PARTITIONED[path.name]
    folder = path.with_name(path.name.removesuffix('.csv.gz'))
    folder.mkdir(exist_ok=True)
    groups = [[] for _ in range(4)]
    for row in rows:
        assert len(row[key]) == 40
        groups[int(row[key][0], 16) // 4].append(row)
    entries = []
    for index, group in enumerate(groups):
        name = f'{index * 4:x}-{index * 4 + 3:x}.csv.gz'
        data = gzip.compress(encode(header, group), mtime=0)
        assert len(data) <= 512000, 'partition exceeds repository blob policy'
        (folder / name).write_bytes(data)
        entries.append(dict(name=name, rows=len(group), bytes=len(data),
                            sha256=hashlib.sha256(data).hexdigest()))
    metadata = dict(schema='git-object-prefix-csv-v1', header=header, key_column=key,
                    rule='first hexadecimal object digit grouped as 0-3, 4-7, 8-b, c-f',
                    rows=len(rows), original_csv_sha256=hashlib.sha256(complete).hexdigest(),
                    original_order='lexicographic by complete row', parts=entries)
    assert rows == sorted(rows), 'complete table order must be canonical'
    (folder / 'index.json').write_text(json.dumps(metadata, indent=2) + '\n')


def read_table(path):
    if path.name not in PARTITIONED:
        with gzip.open(path, 'rt', newline='') as stream:
            return list(csv.DictReader(stream))
    folder = path.with_name(path.name.removesuffix('.csv.gz'))
    metadata = json.loads((folder / 'index.json').read_text())
    assert metadata['schema'] == 'git-object-prefix-csv-v1'
    rows = []
    for entry in metadata['parts']:
        data = (folder / entry['name']).read_bytes()
        assert len(data) == entry['bytes']
        assert hashlib.sha256(data).hexdigest() == entry['sha256']
        reader = csv.reader(io.StringIO(gzip.decompress(data).decode(), newline=''))
        assert next(reader) == metadata['header']
        part = list(reader)
        assert len(part) == entry['rows']
        rows.extend(part)
    rows.sort()
    assert len(rows) == metadata['rows']
    assert hashlib.sha256(encode(metadata['header'], rows)).hexdigest() == metadata['original_csv_sha256']
    return [dict(zip(metadata['header'], row)) for row in rows]


if __name__ == '__main__':
    folder = Path(__file__).resolve().parent
    for name in PARTITIONED:
        print(name, len(read_table(folder / name)), 'rows verified')
