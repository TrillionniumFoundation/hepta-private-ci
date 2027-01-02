"""Offline exact reconstruction of completed fixed multipart outputs; no Torch."""
from io import BytesIO
from pathlib import Path
import hashlib
import json
import stat
import tarfile

PART = 4 << 20


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read(path, expected, maximum):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > maximum):
        raise ValueError('regular bounded retained artifact')
    with path.open('rb') as stream:
        raw = stream.read(maximum + 1)
    if pin(raw) != expected or len(raw) != info.st_size:
        raise ValueError('whole retained artifact identity')
    return raw


def document(raw):
    def pairs(items):
        result = {}
        for key,value in items:
            if key in result:
                raise ValueError('duplicate artifact JSON field')
            result[key] = value
        return result
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite artifact JSON')))


def joined(root, prefix, count, receipt, journal):
    journal.update(status='STARTED',parts=[],current=None)
    if receipt['status'] != 'COMPLETE' or receipt['slots'] != count or len(receipt['parts']) != count:
        raise ValueError('complete fixed stream receipt')
    chunks = []
    for index,item in enumerate(receipt['parts']):
        name = prefix + ('%02d' % index) + '.part'
        journal['current'] = dict(index=index,receipt=item)
        if item['name'] != name or item['status'] != 'COMPLETE':
            raise ValueError('ordered actual complete part')
        raw = read(root/name,item['pin'],PART)
        if index >= receipt['logical_parts'] and raw:
            raise ValueError('empty suffix after complete stream')
        chunks.append(raw)
        journal['parts'].append(dict(name=name,pin=pin(raw)))
    raw = b''.join(chunks)
    if len(raw) > count*PART or pin(raw) != receipt['whole']:
        raise ValueError('complete logical stream pin')
    journal.update(status='COMPLETE',whole=pin(raw),current=None)
    return raw


def decode(root, retained_pins, journal):
    """retained_pins must come from independently accepted original collection."""
    root = Path(root)
    journal.update(status='STARTED',report={},raw={},raw_members=[],current=None)
    try:
        status = document(read(root/'WORKER_STATUS.json',retained_pins['WORKER_STATUS.json'],65536))
        publication = document(read(root/'PUBLICATION.json',retained_pins['PUBLICATION.json'],262144))
        if status['status'] != 'PASS' or status['accepted'] is not True:
            raise ValueError('worker failure is not complete inference acceptance')
        if publication['first_error'] is not None or publication['raw']['status'] != 'COMPLETE':
            raise ValueError('complete raw publication')
        for prefix,count,receipt in (('RESULT',8,publication['report']),('RAW',9,publication['raw']['stream'])):
            for item in receipt['parts']:
                if retained_pins[item['name']] != item['pin']:
                    raise ValueError('same original collection and publication part pin')
        report_raw = joined(root,'RESULT',8,publication['report'],journal['report'])
        raw_tar = joined(root,'RAW',9,publication['raw']['stream'],journal['raw'])
        if status['report_pin'] != pin(report_raw) or status['raw_pin'] != pin(raw_tar):
            raise ValueError('same worker terminal stream identities')
        report = document(report_raw)
        if (report['status'] != 'COMPLETED_BEFORE_PUBLICATION' or report['first_error'] is not None
                or report['work_entered'] != 1 or report['work_returned'] != 1
                or report['work']['status'] != 'COMPLETE'):
            raise ValueError('complete source/identity and one inference result')
        expected = {x['name']:x['read']['observed'] for x in publication['raw']['members']}
        extracted = {}
        with tarfile.open(fileobj=BytesIO(raw_tar),mode='r:') as archive:
            members = archive.getmembers()
            if len(members) > 65 or len(members) != len(expected):
                raise ValueError('bounded exact USTAR member count')
            for member in members:
                journal['current'] = dict(name=member.name,size=member.size)
                if (not member.isfile() or member.name not in expected or member.name in extracted
                        or Path(member.name).name != member.name or member.size > PART
                        or not (member.name.endswith('.bin') or member.name == 'EVENTS.jsonl')):
                    raise ValueError('fixed raw member namespace')
                stream = archive.extractfile(member)
                raw = stream.read(PART + 1)
                stream.close()
                if len(raw) != member.size or pin(raw) != expected[member.name]:
                    raise ValueError('actual raw member full pin')
                extracted[member.name] = raw
                journal['raw_members'].append(dict(name=member.name,pin=pin(raw)))
        if set(extracted) != set(expected) or sum(map(len,extracted.values())) > 34 << 20:
            raise ValueError('complete actual raw inventory')
        journal.update(status='COMPLETE',current=None,new_model_calls=0,
                       returned_original_report_bytes=True,new_mathematical_evaluations=0)
        return report_raw, extracted
    except BaseException as error:
        journal.update(status='FAILED',first_error=dict(type=type(error).__name__,message=str(error)))
        raise
