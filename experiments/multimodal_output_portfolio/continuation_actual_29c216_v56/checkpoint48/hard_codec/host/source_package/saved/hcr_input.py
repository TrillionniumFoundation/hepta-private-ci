"""Finite exact host input descriptors. No truth is filled on behalf of root."""
from pathlib import Path


def descriptor(row, cap, H):
    H.need(type(row) is dict and set(row) == {'path','bytes','sha256'}
        and type(row['path']) is str and row['path'] == str(Path(row['path']))
        and Path(row['path']).is_absolute() and '..' not in Path(row['path']).parts,
        'Full explicit original path and byte descriptor')
    H.valid_pin({k:row[k] for k in ('bytes','sha256')}, cap)
    return row


def validate(value, manifest, H):
    H.need(type(value) is dict and set(value) == {'schema','source_manifest','root_review','producer'}
        and value['schema'] == H.PROFILE+'.saved-input' and H.encode(value['source_manifest']) == H.encode(manifest),
        'Exact own saved source identity')
    review = value['root_review']
    H.need(type(review) is dict and set(review) == {'passed','flags'} and review['passed'] is True
        and H.encode(review['flags']) == H.encode({k:True for k in H.SAVED_FLAGS}),
        'Root actually reviewed four provenance/resource gates; no automatic approval')
    producer = value['producer']
    H.need(type(producer) is dict and set(producer) == {'normal','start','status','read_pages',
        'archive','archive_report','receipt'}, 'All actual producer originals and full lifecycle')
    rows = []
    for name, cap in (('normal',256<<10),('start',128<<10),('status',128<<10),
                       ('archive',8<<20),('archive_report',128<<10),('receipt',128<<10)):
        rows.append((name, descriptor(producer[name], cap, H), cap))
    H.need(type(producer['read_pages']) is list and 1 <= len(producer['read_pages']) <= 16,
        'Every bounded log page in order')
    for i, row in enumerate(producer['read_pages']):
        rows.append(('log%02d'%i, descriptor(row,512<<10,H),512<<10))
    out = H.ROOT/'functional_once_v1'
    for field, filename in (('archive','ORIGINALS.zip'),('archive_report','ARCHIVE_REPORT.json'),('receipt','RECEIPT.json')):
        H.need(producer[field]['path'] == str(out/filename), 'Exact new functional output namespace')
    H.need(len({r['path'] for _,r,_ in rows}) == len(rows)
        and sum(r['bytes'] for _,r,_ in rows) <= 24 << 20,
        'Distinct actual originals within full input cap; no truncated lifecycle')
    return rows
