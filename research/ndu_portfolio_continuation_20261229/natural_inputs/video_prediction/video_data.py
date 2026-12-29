"""Pinned consecutive DAVIS RGB captures, disjoint by capture; no downloads."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
import zlib

PLAN_SHA='53bfcd9fa15af2696905c6919f16558337929edc73250df78a078c813327892f'
FETCH_SHA='40c8f28432828556eea9e23a9959caea978266aaf9f0f1eb7f104b2761139403'
README_SHA='a99c97a7c801aae2722f18d503baaffaa073c4161138bccbc8d76429f9c0f0a7'
SPLITS=dict(train=['dance-jump','mallard-water','stroller','horsejump-low'],validation=['boat','hockey'],test=['camel','goat'])
FRAMES,HEIGHT,WIDTH,CHANNELS=24,32,32,3


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def prepare(source_root,plan_path,fetch_path,output,expected_pillow):
    import PIL
    from PIL import Image,ImageFile
    if PIL.__version__!=expected_pillow:raise ValueError('frozen Pillow version mismatch')
    ImageFile.LOAD_TRUNCATED_IMAGES=False
    source_root,output=Path(source_root).resolve(),Path(output).resolve()
    if output.exists() or Path(__file__).resolve().parent in output.parents:
        raise ValueError('new private subset outside scientific source required')
    plan_raw,fetch_raw=Path(plan_path).read_bytes(),Path(fetch_path).read_bytes()
    if sha(plan_raw)!=PLAN_SHA or sha(fetch_raw)!=FETCH_SHA:raise ValueError('pinned source qualification mismatch')
    plan,fetch=json.loads(plan_raw),json.loads(fetch_raw)
    if plan['splits']!=SPLITS or not fetch['completed'] or fetch['successful_complete_jpegs']!=192:
        raise ValueError('exact preselected captures and 192 complete JPEGs required')
    readme=Path(__file__).with_name('UPSTREAM_README.md').read_bytes()
    if sha(readme)!=README_SHA:raise ValueError('publisher attribution changed')
    attribution=Path(__file__).with_name('ATTRIBUTION.md').read_bytes()
    splits={};members={};seen=set()
    for split,captures in SPLITS.items():
        chunks=[];rows=[]
        for capture in captures:
            for frame,row in enumerate(plan['captures'][capture]['frames']):
                name=f'DAVIS/JPEGImages/480p/{capture}/{frame:05d}.jpg'
                if row['name']!=name or frame>=FRAMES or name in seen:raise ValueError('consecutive selected-frame identity mismatch')
                seen.add(name);p=source_root/capture/f'{frame:05d}.jpg'
                if p.is_symlink() or p.stat().st_size>1024*1024:raise ValueError('bounded regular JPEG required')
                raw=p.read_bytes();receipt=fetch['results'][name]
                if not receipt['completed'] or sha(raw)!=receipt['jpeg_sha256'] or len(raw)!=row['uncompressed_bytes'] or zlib.crc32(raw)&0xffffffff!=row['crc32']:
                    raise ValueError('original complete JPEG identity mismatch')
                with Image.open(io.BytesIO(raw)) as image:
                    original_size=list(image.size)
                    if image.format!='JPEG' or image.height!=480 or not 1<=image.width<=2048 or getattr(image,'n_frames',1)!=1:
                        raise ValueError('expected single 480p JPEG frame')
                    image.load()
                    transformed=image.convert('RGB').resize((WIDTH,HEIGHT),resample=Image.Resampling.BILINEAR)
                    pixels=transformed.tobytes()
                if len(pixels)!=HEIGHT*WIDTH*CHANNELS:raise ValueError('RGB tensor size mismatch')
                chunks.append(pixels);rows.append(dict(source_member=name,capture=capture,frame_index=frame,
                    source_jpeg_bytes=len(raw),source_jpeg_sha256=sha(raw),source_crc32=row['crc32'],
                    original_size=original_size,decoded_rgb8_sha256=sha(pixels)))
        payload=b''.join(chunks);member=split+'.rgb8';members[member]=payload
        splits[split]=dict(captures=captures,frames=len(rows),shape=[len(captures),FRAMES,HEIGHT,WIDTH,CHANNELS],
            windows_per_capture=17,windows=17*len(captures),files={member:dict(bytes=len(payload),sha256=sha(payload))},records=rows)
    if len(seen)!=192:raise ValueError('full preselected frame set required')
    manifest=dict(schema='hepta.davis-rgb-video-subset.v1',source_url=plan['url'],source_etag=plan['etag'],
        source_object_bytes=plan['object_bytes'],source_plan_sha256=PLAN_SHA,source_fetch_receipt_sha256=FETCH_SHA,
        source_license='CC-BY-NC-4.0 according to publisher package Terms of Use; third-party exceptions excluded',
        publisher_readme_sha256=README_SHA,attribution_sha256=sha(attribution),pillow=PIL.__version__,
        resize='decode complete JPEG, RGB conversion, bilinear resize to 32x32, no augmentation or orientation rewrite',
        context_frames=4,future_frames=4,storage_dtype='uint8',normalization='float32(rgb8)/255',
        capture_disjoint=True,frame_index_order_not_archive_order=True,physical_fps_assumed=False,
        annotations_or_audio_used=False,original_pixels_resized=True,raw_images_and_weights_private=True,
        not_a_shared_four_modal_context=True,splits=splits)
    members.update({'manifest.json':canonical(manifest),'ATTRIBUTION.md':attribution,'UPSTREAM_README.md':readme})
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,value in sorted(members.items()):
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,value,compresslevel=6)
    return dict(archive_bytes=output.stat().st_size,archive_sha256=sha(output.read_bytes()),manifest=manifest)


def load_subset(path,expected_sha):
    path=Path(path)
    if path.is_symlink() or path.stat().st_size>4*1024*1024:raise ValueError('bounded private RGB subset required')
    raw=path.read_bytes()
    if sha(raw)!=expected_sha:raise ValueError('fixed RGB subset identity mismatch')
    expected={split+'.rgb8' for split in SPLITS}|{'manifest.json','ATTRIBUTION.md','UPSTREAM_README.md'}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if set(archive.namelist())!=expected or len(archive.namelist())!=len(expected) or archive.testzip() is not None:
            raise ValueError('RGB subset members or CRC mismatch')
        if archive.getinfo('manifest.json').file_size>200000:raise ValueError('oversized video manifest')
        manifest=json.loads(archive.read('manifest.json'))
        if manifest['schema']!='hepta.davis-rgb-video-subset.v1' or manifest['source_plan_sha256']!=PLAN_SHA or manifest['source_fetch_receipt_sha256']!=FETCH_SHA:
            raise ValueError('video provenance mismatch')
        if not manifest['capture_disjoint'] or (manifest['context_frames'],manifest['future_frames'])!=(4,4):
            raise ValueError('capture/window contract mismatch')
        for name,digest in (('UPSTREAM_README.md',README_SHA),('ATTRIBUTION.md',manifest['attribution_sha256'])):
            value=archive.read(name)
            if sha(value)!=digest or value!=Path(__file__).with_name(name).read_bytes():raise ValueError('video attribution mismatch')
        payload={}
        for split,captures in SPLITS.items():
            record=manifest['splits'][split];name=split+'.rgb8';size=len(captures)*FRAMES*HEIGHT*WIDTH*CHANNELS
            if record['captures']!=captures or record['shape']!=[len(captures),FRAMES,HEIGHT,WIDTH,CHANNELS] or archive.getinfo(name).file_size!=size:
                raise ValueError('fixed capture tensor shape mismatch')
            value=archive.read(name)
            if record['files'][name]!=dict(bytes=size,sha256=sha(value)):raise ValueError('video pixel payload identity mismatch')
            for index,item in enumerate(record['records']):
                capture,frame=captures[index//FRAMES],index%FRAMES
                if (item['capture'],item['frame_index'])!=(capture,frame) or item['source_member']!=f'DAVIS/JPEGImages/480p/{capture}/{frame:05d}.jpg':
                    raise ValueError('capture or frame ordering mismatch')
                if sha(value[index*3072:(index+1)*3072])!=item['decoded_rgb8_sha256']:raise ValueError('decoded frame identity mismatch')
            if len(record['records'])!=len(captures)*FRAMES:raise ValueError('frame record count mismatch')
            payload[split]=value
    return manifest,payload


def tensors(path,expected_sha):
    import torch
    manifest,payload=load_subset(path,expected_sha);data={}
    for split,captures in SPLITS.items():
        frames=torch.frombuffer(bytearray(payload[split]),dtype=torch.uint8).reshape(len(captures),FRAMES,HEIGHT,WIDTH,CHANNELS)
        frames=frames.permute(0,1,4,2,3).float().div(255)
        windows=torch.stack([frames[capture,start:start+8] for capture in range(len(captures)) for start in range(17)])
        data[split]=(windows[:,:4],windows[:,4:],torch.arange(len(captures)).repeat_interleave(17))
    return manifest,data


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source-root',required=True)
    parser.add_argument('--plan',required=True);parser.add_argument('--fetch-receipt',required=True)
    parser.add_argument('--output',required=True);parser.add_argument('--pillow-version',required=True)
    args=parser.parse_args();print(json.dumps(prepare(args.source_root,args.plan,args.fetch_receipt,args.output,args.pillow_version),sort_keys=True,indent=2))
