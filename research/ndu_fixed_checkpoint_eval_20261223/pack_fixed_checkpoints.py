"""Create-only byte transport for two fixed checkpoints; never imports ML."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import traceback
import zipfile

import heldout_checkpoints as cp

BANK = dict(bytes=2803293, sha256='173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5')


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open('xb') as f:
        os.chmod(f.fileno(), 0o600)
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    cp.need(path.read_bytes() == raw, 'New private transport readback')
    return dict(name=path.name, **cp.identity(raw))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',',':'), allow_nan=False)+'\n').encode()


def stamp(path):
    s = path.lstat()
    cp.need(stat.S_ISREG(s.st_mode) and not path.is_symlink() and s.st_nlink == 1,
            'Original bounded single-link file')
    return {k:getattr(s,k) for k in ('st_dev','st_ino','st_mode','st_size','st_mtime_ns','st_ctime_ns')}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--archive', required=True)
    ap.add_argument('--bank', required=True)
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    os.umask(0o077)
    archive, bank, root = (Path(v) for v in (args.archive,args.bank,args.output))
    cp.need(all(p.is_absolute() and p.parent.resolve() == p.parent for p in (archive,bank,root)),
            'Canonical original paths and fresh private output')
    cp.need(not root.exists() and not root.is_symlink(), 'Never overwrite earlier byte preparation')
    for p in (archive.parent,bank.parent,Path(__file__).resolve().parent):
        cp.need(root != p and p not in root.parents, 'New output isolated from original input/source roots')
    root.mkdir(mode=0o700)
    report = dict(schema='fixed-pair-byte-only-input-preparation-v1', completed=False,
        model_imported=False, checkpoint_floats_decoded=False, old_eval_outcomes_opened=False,
        input_files={}, original_before={}, original_after={},
        original_byte_identities_before={}, original_byte_identities_after={})
    failed = None
    try:
        report['original_before'] = {str(p):stamp(p) for p in (archive,bank)}
        original = cp.read(archive, cp.ARCHIVE['bytes'])
        cp.need(cp.identity(original) == cp.ARCHIVE, 'Complete original science archive identity')
        report['original_byte_identities_before']['archive'] = cp.identity(original)
        import io
        with zipfile.ZipFile(io.BytesIO(original)) as z:
            cp.need(len(z.namelist()) == len(set(z.namelist())), 'Unique original archive names')
            initial = z.read('checkpoints/initial.f32le')
            head8 = z.read('checkpoints/supervised_08.f32le')
            first_layout = z.read('checkpoints/initial.layout.json')
            second_layout = z.read('checkpoints/supervised_08.layout.json')
        cp.need(cp.identity(initial) == cp.INITIAL and cp.identity(head8) == cp.HEAD8,
                'Full original fixed checkpoint identities')
        cp.verify_layouts(first_layout, second_layout)
        cp.need(head8[:cp.OFFSET] == initial[:cp.OFFSET]
                and head8[cp.END:] == initial[cp.END:], 'Every original non-head byte must match')
        span = head8[cp.OFFSET:cp.END]
        rebuilt, _ = cp.reconstruct(initial, span, first_layout, second_layout)
        cp.need(rebuilt == head8, 'Full byte-for-byte original head8 reconstruction')
        bank_raw = cp.read(bank, BANK['bytes'])
        cp.need(cp.identity(bank_raw) == BANK, 'Full original private bank transport identity')
        report['original_byte_identities_before']['bank'] = cp.identity(bank_raw)
        descriptor = dict(schema='lossless-initial-plus-fixed-head0-span-v1',
            original_archive=cp.ARCHIVE, initial=cp.INITIAL, head8=cp.HEAD8, layouts=cp.LAYOUTS,
            span=dict(offset=cp.OFFSET,bytes=cp.LENGTH,end_exclusive=cp.END,
                      blocks=cp.BLOCKS,sha256=hashlib.sha256(span).hexdigest()),
            non_span_original_bytes_equal=True, all_layout_metadata_except_sha_equal=True)
        descriptor_raw = canonical(descriptor)
        cp.need(len(descriptor_raw) <= 16384, 'Prospective reconstruction descriptor cap')
        values = {'natural-bank.zip':bank_raw,'initial.f32le':initial,
            'head8-head0-span.f32le':span,'initial.layout.json':first_layout,
            'head8.layout.json':second_layout,'checkpoint-reconstruction.json':descriptor_raw}
        cp.need(tuple(sorted(values)) == cp.INPUT_NAMES
                and all(0 < len(v) <= 4194304 for v in values.values())
                and sum(map(len,values.values())) <= 8388608, 'Exact native private input limits')
        for name in cp.INPUT_NAMES:
            report['input_files'][name] = put(root/'inputs'/name,values[name])
        report.update(original_archive=cp.ARCHIVE, original_checkpoint_identities=[cp.INITIAL,cp.HEAD8],
            original_layout_identities=cp.LAYOUTS, transport_descriptor=descriptor,
            complete_original_non_span_bytes_compared=True, full_reconstructed_bytes_equal=True,
            declared_input_bytes=sum(map(len,values.values())), private_input_count=6,
            input_zip_wrapper_not_yet_built=True, compressed_input_size_not_used_for_admission=True)
        report['completed'] = True
    except BaseException as exc:
        failed = exc
        report['failure'] = dict(type=type(exc).__name__,message=str(exc),
                                 traceback=traceback.format_exc())
    finally:
        report['postcheck_failures'] = []
        for label,path,pin in (('archive',archive,cp.ARCHIVE),('bank',bank,BANK)):
            try:
                report['original_after'][str(path)] = stamp(path)
                after = cp.identity(cp.read(path,pin['bytes']))
                report['original_byte_identities_after'][label] = after
                cp.need(after == pin and report['original_byte_identities_before'].get(label) == pin,
                        'Full original input byte identity changed')
                cp.need(report['original_before'].get(str(path)) == report['original_after'][str(path)],
                        'Original input stat identity changed')
            except BaseException as exc:
                failed = failed or exc
                report['postcheck_failures'].append(dict(input=label,type=type(exc).__name__,
                    message=str(exc),traceback=traceback.format_exc()))
        report['completed'] = report['completed'] and failed is None
        put(root/'BYTE_TRANSPORT_PREPARATION.private.json',canonical(report))
    print(json.dumps(dict(completed=report['completed'],model_imported=False,
        checkpoint_floats_decoded=False,input_count=len(report['input_files'])),sort_keys=True))
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
