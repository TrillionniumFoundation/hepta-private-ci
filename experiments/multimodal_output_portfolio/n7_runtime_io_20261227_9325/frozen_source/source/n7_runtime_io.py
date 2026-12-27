"""Explicit N7 v3 source and archive interface, with unchanged numerical code."""
from pathlib import Path
import json,os,zipfile
import actor72_io as original_io
import mm4_archive as original_archive

SOURCE_SCHEMA='ndu.modal4.n7.source.cpu.runtime-io-recovery.v3'
MAX_SOURCE_FILES=256

def manifest(root,filename,expected):
    root=Path(root)
    raw=original_io.read(root/filename,1<<20)
    if original_io.identity(raw)['sha256']!=expected:
        raise ValueError('Frozen manifest hash differs')
    row=json.loads(raw);files=row['files']
    if type(files) is not dict:raise ValueError('Exact source mapping')
    if len(files)<=192:
        return original_io.manifest(root,filename,expected)
    if (filename!='SOURCE_MANIFEST.json' or row.get('schema')!=SOURCE_SCHEMA
            or not 193<=len(files)<=MAX_SOURCE_FILES):
        raise ValueError('Only the separately versioned finite N7 source extension')
    from n7_contract import ROOT,STAGES
    task=Path(ROOT)
    allowed={task/'frozen_source',task/'interface_qualification_v1/source_copy'}
    allowed.update(task/r['output']/'control/source' for r in STAGES.values())
    if root not in allowed:raise ValueError('Only exact declared N7 source locations')
    observed=original_io.inventory(root,1<<20)
    if set(observed)!=set(files)|{filename}:
        raise ValueError('Complete frozen membership differs')
    for name,pin in files.items():
        original_io.relative(name)
        if observed[name]!=pin:raise ValueError('Frozen member differs: '+name)
    profile=json.loads(original_io.read(root/'RUNTIME_IO_RECOVERY.json',1<<20,files['RUNTIME_IO_RECOVERY.json']))
    if (profile['new_source_member_limit']!=MAX_SOURCE_FILES
            or profile['original_source_member_limit']!=192
            or profile['new_source_members']!=len(files)
            or profile['numerical_method_source_changed'] is not False
            or profile['source_and_archive_interfaces_changed'] is not True):
        raise ValueError('Explicit changed source-interface contract')
    return files

class CappedWriter:
    """Enforce the physical byte cap on every ZIP header/body/footer write."""
    def __init__(self,stream,cap):
        if type(cap) is not int or cap<22:raise ValueError('Physical archive cap')
        self.stream,self.cap,self.name=stream,cap,stream.name
        self.maximum_written_extent=0
    def tell(self):return self.stream.tell()
    def seekable(self):return True
    def writable(self):return True
    def flush(self):return self.stream.flush()
    def write(self,body):
        end=self.tell()+len(body)
        if end>self.cap:raise ValueError('Physical ZIP cap before write')
        n=self.stream.write(body)
        self.maximum_written_extent=max(self.maximum_written_extent,self.tell())
        if n!=len(body):raise OSError('Complete archive write required')
        return n
    def seek(self,offset,whence=0):
        if whence==0:position=offset
        elif whence==1:position=self.tell()+offset
        elif whence==2:position=os.fstat(self.stream.fileno()).st_size+offset
        else:raise ValueError('Archive seek mode')
        if not 0<=position<=self.cap:raise ValueError('Bounded archive seek')
        return self.stream.seek(position,0)

def preserve(root,archive,cap):
    root,archive=Path(root),Path(archive)
    errors=[];files={};manifest_pin=None;max_extent=0
    try:
        files=original_archive.inventory(root,min(cap,original_archive.RAW_CAP))
    except BaseException as exc:original_io.error_row(errors,'complete_inventory',exc)
    try:
        manifest_pin=original_archive._manifest(root,files,list(errors))
    except BaseException as exc:original_io.error_row(errors,'manifest',exc)
    try:
        if (not archive.is_absolute() or any(p.is_symlink() for p in (archive,*archive.parents))
                or archive.exists()):
            raise ValueError('Create-only absolute nonsymlink new archive')
        names=list(files)
        if manifest_pin is not None:names.append('FILE_MANIFEST.json')
        pins={**files}
        if manifest_pin is not None:pins['FILE_MANIFEST.json']=manifest_pin
        # An explicit finite conservative ZIP framing reserve replaces the old
        # unconditional 64 MiB per-next-member reserve. The writer also enforces
        # the unchanged cap independently on every real header/body/footer write.
        reserve=1024+sum(512+2*len(n.encode('utf8')) for n in names)
        if sum(pins[n]['bytes'] for n in names)+reserve>cap:
            raise ValueError('Complete data and bounded ZIP framing exceed physical cap')
        fd=os.open(archive,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:
            bounded=CappedWriter(stream,cap)
            with zipfile.ZipFile(bounded,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
                for name in names:
                    original_io.relative(name)
                    if original_io.record(root/name,cap)!=pins[name]:
                        raise ValueError('Original changed before archive append')
                    z.write(root/name,name)
            stream.flush();os.fsync(stream.fileno());max_extent=bounded.maximum_written_extent
        directory=os.open(archive.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(directory)
        finally:os.close(directory)
    except BaseException as exc:original_io.error_row(errors,'archive_create_write_close',exc)
    actual=checked=None
    try:actual=original_io.record(archive,cap)
    except BaseException as exc:original_io.error_row(errors,'archive_identity',exc)
    if not errors:
        try:checked=original_archive.verify_archive(root,archive,actual,cap)
        except BaseException as exc:original_io.error_row(errors,'archive_complete_verify',exc)
    return {'archive':str(archive),'archive_record':actual,
        'preservation_passed':not errors,'within_fixed_cap':actual is not None,
        'full_member_sha_and_eof_crc_checked':checked is not None,'verification':checked,
        'errors':errors,'partial_originals_preserved':True,'archive_compression':'ZIP_STORED',
        'runtime_io_interface':'ndu.n7.runtime-io.v3','physical_cap_bytes':cap,
        'maximum_written_extent':max_extent,'each_actual_write_physically_capped':True,
        'expanded_inventory_and_EOF_CRC_verifier_unchanged':True}
