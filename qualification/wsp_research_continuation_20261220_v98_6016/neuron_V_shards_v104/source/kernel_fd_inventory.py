"""Explicit full file-backed image contract; the old inventory is unchanged.

No import-time observation. Caller provides its original cooperative budget
and a bounded durable journal. No privileges, model, RNG or mappings change.
"""
from pathlib import Path
import errno
import hashlib
import os
import stat
import sys

SCHEMA = 'observed-runtime-kernel-fd-v102-v1'
CONTRACT = 'all-file-mappings-kernel-fd-content-and-stability-v1'
MAX_FILE, MAX_CONTENT_READ = 256 << 20, 768 << 20
MAX_MAPS, MAX_ROWS, MAX_FILES, MAX_LINK, CHUNK = 1 << 20, 8192, 8192, 4096, 65536


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def meta(s):
    return {'dev':s.st_dev,'dev_major':os.major(s.st_dev),'dev_minor':os.minor(s.st_dev),
        'ino':s.st_ino,'size':s.st_size,'mode':s.st_mode,'nlink':s.st_nlink,
        'mtime_ns':s.st_mtime_ns,'ctime_ns':s.st_ctime_ns}


def ordinary(s, image):
    need(stat.S_ISREG(s.st_mode) and 0 <= s.st_size <= MAX_FILE, 'bounded regular runtime file')
    if image:
        need(s.st_size > 0 and s.st_nlink > 0, 'nonempty linked runtime image')


def canonical_range(text):
    need(type(text) is str and text.count('-') == 1, 'one original address range')
    a,b=text.split('-'); alphabet=frozenset('0123456789abcdef')
    need(1 <= len(a) <= 16 and 1 <= len(b) <= 16 and set(a) <= alphabet and set(b) <= alphabet,
         'original lower-hex 64-bit address words')
    start,end=int(a,16),int(b,16)
    need(0 <= start < end < 1 << 64, 'ordered original mapping addresses')
    # Fixed Linux v6.12 fs/proc/base.c emits %lx-%lx; extra leading zeros reject.
    return start,end,format(start,'x')+'-'+format(end,'x')


def parse_maps(raw):
    need(type(raw) is bytes and len(raw) <= MAX_MAPS, 'bounded actual maps bytes')
    lines=raw.decode('utf-8','strict').splitlines()
    need(len(lines) <= MAX_ROWS, 'finite complete maps row count')
    rows,other,starts=[],[],set()
    for ordinal,line in enumerate(lines):
        fields=line.split(None,5); need(len(fields) >= 5, 'complete maps fields')
        start,end,name=canonical_range(fields[0])
        need(start not in starts, 'one observed VMA per starting address'); starts.add(start)
        path=fields[5] if len(fields)==6 else None
        if path is None or path.startswith('['):
            other.append({'ordinal':ordinal,'line':line}); continue
        need(path.startswith('/') and not path.endswith(' (deleted)'),
             'every named file mapping absolute and not deleted')
        need('\x00' not in path and len(path.encode()) <= MAX_LINK, 'bounded original mapping path')
        dev=fields[3].split(':')
        need(len(dev)==2 and all(1 <= len(x) <= 16 and set(x) <= frozenset('0123456789abcdef') for x in dev),
             'maps device words')
        need(fields[4].isascii() and fields[4].isdecimal(), 'maps inode word')
        inode=int(fields[4]); need(inode > 0, 'linked file mapping inode')
        rows.append({'ordinal':ordinal,'line':line,'start':start,'end':end,
            'canonical_range':name,'kernel_path':'/proc/self/map_files/'+name,
            'original_range':fields[0],'permissions':fields[1],'offset':fields[2],
            'maps_dev_major':int(dev[0],16),'maps_dev_minor':int(dev[1],16),
            'maps_ino':inode,'path':path})
    need(bool(rows), 'nonempty actual file-backed image set')
    return rows,other


def module_files(excluded_source_roots):
    roots=tuple(str(Path(p).resolve(strict=True))+os.sep for p in excluded_source_roots)
    files,origins=set(),{}
    for name,module in tuple(sys.modules.items()):
        path=getattr(module,'__file__',None)
        if name=='__main__' or not path or path.startswith('<'): continue
        path=str(Path(path).resolve(strict=True))
        if any(path.startswith(root) for root in roots): continue
        files.add(path); origins[name]=path
        cached=getattr(module,'__cached__',None)
        if cached and Path(cached).is_file(): files.add(str(Path(cached).resolve(strict=True)))
    need(len(files) <= MAX_FILES, 'original finite runtime file cap')
    return files,dict(sorted(origins.items()))


class Audit:
    def __init__(self, checkpoint, emit):
        need(callable(checkpoint) and callable(emit), 'actual budget and durable journal callbacks')
        self.checkpoint,self.emit=checkpoint,emit
        self.content_bytes=self.maps_bytes=self.events=self.complete_pairs=self.covered_map_rows=0
        self.stage='initial'

    def event(self, kind, value, check=True):
        if check: self.checkpoint()
        self.emit({'sequence':self.events,'kind':kind,'contract':CONTRACT,
            'content_bytes_read':self.content_bytes,'maps_bytes_read':self.maps_bytes,'value':value})
        self.events+=1

    def maps(self, label):
        self.checkpoint()
        fd=os.open('/proc/self/maps',os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
        try:
            parts,total=[],0
            while True:
                self.checkpoint()
                b=os.read(fd,min(CHUNK,MAX_MAPS+1-total)); self.maps_bytes+=len(b)
                if not b: break
                total+=len(b); need(total <= MAX_MAPS, 'complete process maps at original cap')
                parts.append(b)
            raw=b''.join(parts)
        finally: os.close(fd)
        need(self.maps_bytes <= 2*(MAX_MAPS+1), 'two bounded maps snapshots including rejection overrun byte')
        rows,other=parse_maps(raw)
        self.event('maps_'+label,{'raw_utf8':raw.decode(),'raw_pin':pin(raw),
                   'file_rows':len(rows),'nonfile_rows':len(other)})
        return raw,rows,other

    def reserve(self, count):
        need(type(count) is int and count >= 0 and self.content_bytes+count <= MAX_CONTENT_READ,
             'all actual content streams and EOF probes fit original 768 MiB cap')

    def read(self, fd, count):
        self.checkpoint(); self.reserve(count)
        b=os.read(fd,count); self.content_bytes+=len(b)
        need(self.content_bytes <= MAX_CONTENT_READ, 'all actual bytes charged')
        return b

    def piece(self, fd, count):
        parts,left=[],count
        while left:
            b=self.read(fd,left); need(bool(b), 'full held-file content read')
            parts.append(b); left-=len(b)
        return b''.join(parts)

    def link(self, path):
        value=os.readlink(path)
        need(value.startswith('/') and not value.endswith(' (deleted)') and len(value.encode()) <= MAX_LINK,
             'normal absolute nondeleted kernel link')
        return value

    def pair(self, kind, kernel_path, named_path, map_rows):
        """Hold a representative image+named FD; open at most one extra VMA FD."""
        self.stage=kind+':'+kernel_path
        self.event('pair_begin',{'kind':kind,'kernel_path':kernel_path,'named_path':named_path,
                               'map_ordinals':[x['ordinal'] for x in map_rows]})
        actual_fd,named_fd=None,None
        try:
            link_before=self.link(kernel_path)
            resolved=str(Path(named_path).resolve(strict=True))
            need(str(Path(link_before).resolve(strict=True)) == resolved,
                 'kernel link target and bound named path agree')
            need(kernel_path=='/proc/self/exe' or any(kernel_path==x['kernel_path'] for x in map_rows),
                 'only kernel namespace from actual maps')
            actual_fd=os.open(kernel_path,os.O_RDONLY|os.O_CLOEXEC)
            named_fd=os.open(resolved,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
            ai,ni=os.fstat(actual_fd),os.fstat(named_fd)
            ordinary(ai,True); ordinary(ni,True); am,nm=meta(ai),meta(ni)
            # Device/inode checks are made in the actual held-FD namespace.
            # The original maps tuple is always retained, never forged equal.
            need(am == nm, 'kernel FD and named FD identify the same stable file object')
            links=[]
            for row in map_rows:
                self.checkpoint(); ref=self.link(row['kernel_path'])
                need(str(Path(ref).resolve(strict=True)) == resolved, 'every VMA link names this image')
                fd=os.open(row['kernel_path'],os.O_RDONLY|os.O_CLOEXEC)
                try:
                    rm=meta(os.fstat(fd))
                    need(rm == am and rm['ino'] == row['maps_ino'],
                         'every VMA FD binds held object and original inode')
                    need(meta(os.fstat(fd)) == rm and self.link(row['kernel_path']) == ref,
                         'stable per-range held FD and link')
                finally: os.close(fd)
                links.append((row,ref))
                self.event('range_bound',{'ordinal':row['ordinal'],'kernel_path':row['kernel_path'],
                    'original_range':row['original_range'],'original_map_line':row['line'],
                    'actual_fd':rm,'maps_device_matches_actual_fd':
                    (row['maps_dev_major'],row['maps_dev_minor']) == (rm['dev_major'],rm['dev_minor']),
                    'maps_inode_matches_actual_fd':True})
                self.covered_map_rows+=1
            self.reserve(ai.st_size+ni.st_size+2)
            ah,nh,remaining=hashlib.sha256(),hashlib.sha256(),ai.st_size
            while remaining:
                count=min(CHUNK,remaining)
                a,b=self.piece(actual_fd,count),self.piece(named_fd,count)
                ah.update(a); nh.update(b)
                need(a == b, 'every held-image byte equals named-file byte')
                remaining-=count
            self.reserve(2)
            ae=self.read(actual_fd,1)
            ne=self.read(named_fd,1)
            need(not ae and not ne, 'both independent EOF probes observed and charged')
            need(meta(os.fstat(actual_fd)) == am and meta(os.fstat(named_fd)) == nm
                 and meta(os.stat(resolved,follow_symlinks=False)) == nm,
                 'image and named metadata stable through complete streams')
            need(self.link(kernel_path) == link_before
                 and str(Path(named_path).resolve(strict=True)) == resolved,
                 'kernel and named identities stable through content read')
            for row,ref in links:
                self.checkpoint()
                need(self.link(row['kernel_path']) == ref, 'same VMA link after full content read')
                fd=os.open(row['kernel_path'],os.O_RDONLY|os.O_CLOEXEC)
                try:
                    need(meta(os.fstat(fd)) == am, 'same VMA object after full content read')
                finally: os.close(fd)
            need(ah.digest() == nh.digest(), 'matched complete image digests')
            record={'path':resolved,'bytes':ai.st_size,'sha256':ah.hexdigest()}
            self.complete_pairs+=1
            self.event('pair_complete',{'kind':kind,'file':record,'image_fd':am,'named_fd':nm,
                'map_rows':len(map_rows),'EOF_returned_bytes':[len(ae),len(ne)],
                'all_range_fds_bound':True,'full_content_equal':True})
            return record,am
        finally:
            if named_fd is not None: os.close(named_fd)
            if actual_fd is not None: os.close(actual_fd)

    def file(self, path):
        self.stage='module:'+path; self.checkpoint()
        fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
        try:
            before=os.fstat(fd); ordinary(before,False); self.reserve(before.st_size+1)
            digest,left=hashlib.sha256(),before.st_size
            while left:
                b=self.piece(fd,min(CHUNK,left)); digest.update(b); left-=len(b)
            eof=self.read(fd,1)
            need(not eof and meta(os.fstat(fd)) == meta(before)
                 and meta(os.stat(path,follow_symlinks=False)) == meta(before),
                 'source/cache complete EOF and stable ordinary file')
            row={'path':path,'bytes':before.st_size,'sha256':digest.hexdigest()}
            self.event('ordinary_file_complete',{'file':row,'metadata':meta(before),
                                                'EOF_returned_bytes':len(eof)})
            return row,meta(before)
        finally: os.close(fd)


def inventory(excluded_source_roots, checkpoint, emit):
    """One observation; first failure stops every later probe.

    emit must persist each record under the caller's unchanged artifact caps.
    A journal failure is rejection. The pinned caller must preload dependencies
    of emit and separately bind every excluded source. No numerical workload
    or qualification executes here merely by importing this module.
    """
    a=Audit(checkpoint,emit)
    try:
        need(sys.platform=='linux' and sys.maxsize == (1 << 63)-1, 'explicit Linux 64-bit contract')
        files_before,origins_before=module_files(excluded_source_roots)
        raw_before,mapped_rows,others=a.maps('before')
        groups,named_seen={},{}
        for row in mapped_rows:
            resolved=str(Path(row['path']).resolve(strict=True))
            key=(resolved,row['maps_dev_major'],row['maps_dev_minor'],row['maps_ino'])
            prior=named_seen.setdefault(resolved,key)
            need(prior == key, 'one backing tuple per resolved named image')
            groups.setdefault(key,[]).append(row)
        need(len(groups) <= MAX_FILES, 'original finite mapped image cap')
        executable=str(Path(sys.executable).resolve(strict=True))
        records,final_metadata={},{}
        record,metadata=a.pair('proc_exe','/proc/self/exe',executable,[])
        records[executable],final_metadata[executable]=record,metadata
        mapped_paths=[]
        for key,rows in groups.items():
            record,metadata=a.pair('all_map_ranges',rows[0]['kernel_path'],rows[0]['path'],rows)
            path=record['path']
            need(path not in records or (records[path] == record and final_metadata[path] == metadata),
                 'same interpreter content and metadata throughout duplicate role')
            records[path],final_metadata[path]=record,metadata; mapped_paths.append(path)
        files=files_before | set(mapped_paths) | {executable}
        need(len(files) <= MAX_FILES, 'original total runtime file count cap')
        for path in sorted(files-set(records)):
            records[path],final_metadata[path]=a.file(path)
        for path,expected in sorted(final_metadata.items()):
            a.checkpoint()
            need(meta(os.stat(path,follow_symlinks=False)) == expected,
                 'all named file metadata still stable at end of inventory')
        raw_after,after_rows,other_after=a.maps('after')
        # Anonymous allocations may move file rows' ordinal indices. Every
        # complete file-map line itself, including addresses/offset/perms and
        # original device/inode/path, must remain exactly present and ordered.
        need([r['line'] for r in mapped_rows] == [r['line'] for r in after_rows],
             'complete file-mapping set and all original tuples unchanged')
        files_after,origins_after=module_files(excluded_source_roots)
        need(files_before == files_after and origins_before == origins_after,
             'complete module/cache origin closure unchanged during inventory')
        need(a.covered_map_rows == len(mapped_rows) and len(set(mapped_paths)) == len(groups)
             and a.complete_pairs == len(groups)+1, 'every file mapping and executable fully covered')
        a.checkpoint()
        result={'schema':SCHEMA,'contract':CONTRACT,'python_version':sys.version,
            'executable':executable,'files':[records[p] for p in sorted(records)],
            'total_bytes':sum(r['bytes'] for r in records.values()),
            'module_origins':origins_before,'mapped_paths':sorted(mapped_paths),
            'numpy_loaded':'numpy' in sys.modules,
            'all_file_backed_images_via_kernel_fds':True,
            'actual_kernel_and_named_fd_device_inode_checked':True,
            'original_maps_inode_checked':True,
            'maps_device_field_preserved_as_separate_namespace':True,
            'coverage':{'original_file_map_rows':len(mapped_rows),'covered_map_rows':a.covered_map_rows,
                'mapped_file_groups':len(groups),'complete_content_pairs':a.complete_pairs,
                'module_and_image_files':len(records),'original_nonfile_map_rows':len(others),
                'final_nonfile_map_rows':len(other_after)},
            'original_maps':pin(raw_before),'final_maps':pin(raw_after),
            'content_bytes_read':a.content_bytes,'maps_bytes_read':a.maps_bytes,
            'full_in_memory_code_identity_claimed':False,'no_new_privileges_or_retries':True}
        a.event('inventory_complete',result)
        a.checkpoint()
        return result
    except BaseException as exc:
        failure={'stage':a.stage,'type':type(exc).__name__,'errno':getattr(exc,'errno',None),
            'message':str(exc)[:1000],'completed':False,
            'permission_refusal':isinstance(exc,OSError) and exc.errno in (errno.EACCES,errno.EPERM),
            'covered_map_rows_prefix':a.covered_map_rows,'complete_pairs_prefix':a.complete_pairs,
            'subsequent_observations_stopped':True}
        try:
            a.event('inventory_rejected',failure,check=False)
        except BaseException:
            pass
        # Hard-limit/disk failure may prevent the last record. It never turns
        # the retained completed prefix into a successful whole observation.
        raise


def content_contract(observation):
    """Address-independent projection for separately source-bound G/E/V runs.

    Each invocation must actually pass its own full FD observation. This helper
    is not an owner interface and cannot authenticate caller-supplied summaries.
    Raw addresses and device namespaces remain in the durable journal.
    """
    need(observation['schema']==SCHEMA and observation['contract']==CONTRACT
         and observation['all_file_backed_images_via_kernel_fds']
         and observation['actual_kernel_and_named_fd_device_inode_checked']
         and observation['original_maps_inode_checked'], 'actual new observation contract')
    return {key:observation[key] for key in
        ('schema','contract','python_version','executable','files','module_origins','mapped_paths')}
