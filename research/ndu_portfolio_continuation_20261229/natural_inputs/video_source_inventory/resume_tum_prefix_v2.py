"""Resume the same bounded official RGB prefix; no model or media generation."""
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import signal
import tarfile
import time
import urllib.request

ROOT = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
SOURCE = ROOT/'continuation-20261229/natural_inputs/video_source_inventory/inspect_tum_prefix.py'
OLD = ROOT/'private-inputs/tum-xyz-prefix-20261229-v1/xyz_bytes_0_4194303.gz.part'
OUT = ROOT/'private-inputs/tum-xyz-prefix-20261229-v2'
OLD_SHA = 'c9186de504ecebf04d1839e47d5721870307a78c780a1dd53d8c4aadc5404bd9'
INSPECTOR_SHA = 'a6e48b9cf4cdf90fd09a2a95c0f13581a5691a99914d3f839f8118b282106194'
URL = 'https://webshare.cvg.cit.tum.de/g/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_xyz.tgz'
ETAG = '"1ab70def-4ae2a1dc2ae80"'
TOTAL, PREFIX_CAP = 448204271, 4194304


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def timeout(signum, frame):
    raise TimeoutError('bounded source continuation deadline')


def inspect(prefix, module, report):
    records, frames = [], []
    with prefix.open('rb') as file, gzip.GzipFile(fileobj=file) as compressed:
        reader = module.BoundedReader(compressed)
        try:
            with tarfile.open(fileobj=reader, mode='r|') as archive:
                for member in archive:
                    path = Path(member.name)
                    if path.is_absolute() or '..' in path.parts or member.issym() or member.islnk():
                        raise ValueError('unsafe tar member')
                    row = dict(member=member.name, bytes=member.size, directory=member.isdir())
                    if member.isfile():
                        if member.size > 2097152:
                            raise ValueError('member exceeds fixed 2 MiB cap')
                        raw = archive.extractfile(member).read(member.size+1)
                        if len(raw) != member.size:
                            raise EOFError('incomplete member in retained prefix')
                        row['sha256'] = sha(raw)
                        if '/rgb/' in member.name and member.name.endswith('.png'):
                            if not re.fullmatch(r'[0-9]+\.[0-9]+\.png',path.name):
                                raise ValueError('unexpected RGB timestamp filename')
                            png = module.png_metadata(raw)
                            if tuple(png[k] for k in ('width','height','bit_depth','color_type','compression','filter_method','interlace')) != (640,480,8,2,0,0,0):
                                raise ValueError('unexpected source PNG representation')
                            target = OUT/'complete_rgb'/path.name
                            target.parent.mkdir(exist_ok=True)
                            if target.exists():
                                raise ValueError('duplicate RGB source filename')
                            target.write_bytes(raw)
                            row.update(png=png, timestamp_from_filename=path.stem, private_path=str(target), full_png_chunk_crc_verified=True)
                            frames.append(row)
                        elif member.name.endswith('/rgb.txt'):
                            if len(raw)>131072:
                                raise ValueError('timestamp index exceeds bound')
                            target=OUT/'rgb.txt';target.write_bytes(raw)
                            report['rgb_txt']=dict(bytes=len(raw),sha256=sha(raw),private_path=str(target))
                    records.append(row)
        except (EOFError,tarfile.ReadError) as error:
            report['expected_incomplete_archive']=type(error).__name__+': '+str(error)
        finally:
            report.update(expanded_bytes_read=reader.count,complete_member_records=records,
                complete_rgb_png_count=len(frames),complete_rgb_png_metadata=frames,pixel_decoding_performed=False)


def main():
    old=OLD.read_bytes()
    assert len(old)==279772 and sha(old)==OLD_SHA
    assert sha(SOURCE.read_bytes())==INSPECTOR_SHA
    spec=importlib.util.spec_from_file_location('pinned_tum_prefix_inspector',SOURCE)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    OUT.mkdir(parents=True,exist_ok=False)
    prefix=OUT/'xyz_bytes_0_4194303.gz.part';prefix.write_bytes(old)
    start=len(old);received=0;started=time.monotonic()
    report=dict(schema='hepta.tum-rgb-prefix-continuation.v2',source_sha256=sha(Path(__file__).read_bytes()),
        pinned_inspector_sha256=INSPECTOR_SHA,old_prefix_sha256=OLD_SHA,old_prefix_bytes=start,
        old_prefix_preserved=True,requested_url=URL,expected_etag=ETAG,expected_object_bytes=TOTAL,
        requested_range=[start,PREFIX_CAP-1],max_new_network_bytes=PREFIX_CAP-start,max_cumulative_prefix_bytes=PREFIX_CAP,
        network_deadline_seconds=240,metadata_deadline_seconds=30,full_archive_downloaded=False,
        model_execution=False,scientific_training_configuration_frozen=False,range_download_complete=False,
        transport_revision_reason='v1 obtained only 279772 bytes in 25 network seconds; resume same exact object and 4 MiB cumulative cap with a 240 second source-only budget')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(240)
    try:
        request=urllib.request.Request(URL,headers={'Range':f'bytes={start}-{PREFIX_CAP-1}','If-Range':ETAG,'Accept-Encoding':'identity'})
        with urllib.request.urlopen(request,timeout=30) as response:
            report.update(http_status=response.status,content_range=response.headers.get('Content-Range'),
                etag=response.headers.get('ETag'),resolved_url=response.url,content_length=response.headers.get('Content-Length'))
            if response.status!=206 or report['content_range']!=f'bytes {start}-{PREFIX_CAP-1}/{TOTAL}' or report['etag']!=ETAG:
                raise ValueError('range/version contract failed; body not consumed')
            with prefix.open('ab') as output:
                while received<PREFIX_CAP-start:
                    chunk=response.read1(min(65536,PREFIX_CAP-start-received))
                    if not chunk:
                        break
                    output.write(chunk);received+=len(chunk)
            if received!=PREFIX_CAP-start:
                raise EOFError('requested range incomplete')
        report['range_download_complete']=True
    except Exception as error:
        report['transport_error']=type(error).__name__+': '+str(error)
    finally:
        signal.alarm(0)
        report['network_seconds']=time.monotonic()-started
        signal.alarm(30)
        try:
            inspect(prefix,module,report)
        except Exception as error:
            report['inspection_error']=type(error).__name__+': '+str(error)
        finally:
            signal.alarm(0)
        report.update(new_network_bytes=received,cumulative_prefix_bytes=prefix.stat().st_size,
            cumulative_prefix_sha256=sha(prefix.read_bytes()),prefix_private_path=str(prefix),
            old_prefix_unchanged=sha(OLD.read_bytes())==OLD_SHA,elapsed_seconds=time.monotonic()-started)
        receipt=OUT/'FETCH_AND_MEMBER_RECEIPT.json'
        receipt.write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n')
        print(json.dumps(dict(receipt_path=str(receipt),receipt_sha256=sha(receipt.read_bytes()),report=report)),flush=True)


if __name__=='__main__':
    main()
