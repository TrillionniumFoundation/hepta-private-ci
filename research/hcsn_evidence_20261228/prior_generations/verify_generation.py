"""Read-only source index and syntax check. No retrieved code is executed."""
import argparse
import ast
import csv
from hashlib import sha1,sha256
from pathlib import Path

HERE=Path(__file__).resolve().parent


def check(ok,why):
    if not ok:raise ValueError(why)


def proof(raw):
    tree=ast.parse(raw)
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Generations')
    methods={n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
    checks=[
        ('__init__','base != edit and set(versions) == {base,edit}'),
        ('__init__','(base,edit)'),
        ('_current','row[1] == self.ids[row[0] % 2]'),
        ('switch','target == self.ids[(n+1) % 2]'),
        ('switch','(n,version) == expected'),
        ('switch','(n+1,version,target,*self.ids)')]
    for method,source in checks:
        pattern=ast.dump(ast.parse(source,mode='eval').body)
        check(any(ast.dump(node)==pattern for node in ast.walk(methods[method])),method)
    flags=[n for n in ast.walk(methods['__init__']) if isinstance(n,ast.Assign)
           and any(ast.unparse(t)=='self.ids' for t in n.targets)]
    check(len(flags)==1 and ast.unparse(flags[0].value)=='(base, edit)','ordered pair')
    print('Found the fixed pair and parity conditions in initialization, read and switch')


def validate(folder):
    with (HERE/'sources.tsv').open(encoding='utf-8') as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    check(len({r['blob'] for r in rows})==len(rows),'duplicate object')
    source={}
    for row in rows:
        oid=row['blob']
        path=next((folder/name for name in [oid,'extra-'+oid] if (folder/name).is_file()),None)
        check(path is not None,oid)
        raw=path.read_bytes()
        check(len(raw)==int(row['bytes']) and sha256(raw).hexdigest()==row['sha256'],'file mismatch')
        check(sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==oid,'git object')
        source[Path(row['path']).name]=raw
    proof(source['event_generations.py'])
    body=source['pft_parameter_shards.rs'].decode()
    for phrase in ('const MAX_SHARD_BYTES: u64 = 64 * 1024 * 1024;',
                   '!(2..=16).contains(&expected.logical_owners)',
                   'shards.len() != expected.logical_owners as usize',
                   'total != expected.trainable_parameters','bytes > MAX_SHARD_BYTES',
                   'Self::Float32LittleEndian => 4','Self::Float64LittleEndian => 8'):
        check(phrase in body,'PFT shard contract')
    check(b'outcome.accounted_parameters != expected.trainable_parameters'
          in source['pft_boundary_candidate.rs'],'accounted count')
    enum=source['cell_role.rs'].decode().split('pub enum CellRoleV1 {',1)[1].split('}',1)[0]
    names=[s.strip() for s in enum.split(',') if s.strip()]
    text=source['CELL_REQUIREMENTS.md'].decode()
    table=text.split('| Family | Current role |',1)[1].split('\n\n',1)[0]
    roles=[s.strip() for row in table.splitlines()[2:] for s in row.split('|')[2].split(',')]
    check(sorted(roles)==sorted(names) and len(set(roles))==11,'runtime role names')
    print('Confirmed',len(rows),'reference objects')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    validate(p.parse_args().folder)
