"""Full compressed/raw SHA and zlib EOF using bounded 64 KiB blocks.

retain=False never materializes a whole raw value. A graph explicitly asks
for retain=True; its immutable bytes remain owned by that graph as in R1.
No NumPy, producer/native import, host setting or shared-cache eviction.
"""
from pathlib import Path
import hashlib, os, re, stat, zlib
import h2_saved_contract as C
import h2_saved_io as io
import recovery_contract as R


def word(s):return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def verify_blob(root,descriptor,registered,checkpoint,*,retain=False):
    p=descriptor
    io.require(type(p) is dict and set(p)=={'bytes','sha256','compressed'}
        and type(p['bytes']) is int and 0<=p['bytes']<=C.BLOB_CAP,
        'unchanged bounded complete raw descriptor')
    digest=p['sha256']
    io.require(type(digest) is str and re.fullmatch('[0-9a-f]{64}',digest) is not None
        and io.exact(registered.get(digest),p),'exact original registered raw descriptor')
    cp=p['compressed']
    io.require(type(cp) is dict and {'bytes','sha256'}<=set(cp)
        and type(cp['bytes']) is int and 0<cp['bytes']<=C.BLOB_CAP
        and type(cp['sha256']) is str and re.fullmatch('[0-9a-f]{64}',cp['sha256']) is not None,
        'unchanged bounded complete compressed descriptor')
    path=Path(root)/'blobs'/(digest+'.zlib')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    compressed_hash=hashlib.sha256();raw_hash=hashlib.sha256()
    nc=nr=chunks=raw_chunks=0;dec=zlib.decompressobj()
    saved=bytearray() if retain else None
    try:
        s=os.fstat(fd);before=word(s)
        io.require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==cp['bytes'],
            'bounded single-link immutable original compressed file')
        while True:
            checkpoint();block=os.read(fd,R.STREAM_BYTES)
            if not block:break
            nc+=len(block);chunks+=1
            io.require(nc<=cp['bytes'] and not dec.eof,'one member, no bytes after zlib EOF')
            compressed_hash.update(block);pending=block
            while True:
                checkpoint()
                limit=min(R.STREAM_BYTES,p['bytes']+1-nr)
                raw=dec.decompress(pending,limit)
                nr+=len(raw);raw_chunks+=1
                io.require(nr<=p['bytes'] and not dec.unused_data,'raw cap and no concatenated/trailing member')
                raw_hash.update(raw)
                if saved is not None:saved.extend(raw)
                following=dec.unconsumed_tail
                io.require(not following or len(following)<len(pending) or bool(raw),
                    'bounded decoder makes input or output progress')
                if following:
                    pending=following;continue
                if len(raw)==limit and not dec.eof:
                    # Drain bounded zlib output buffered after all supplied
                    # compressed input was consumed; never use unbounded flush.
                    pending=b'';continue
                break
        # flush must not turn a truncated stream into an accepted result.
        io.require(dec.eof and not dec.unused_data and not dec.unconsumed_tail,
            'complete single zlib EOF, no trailing or unconsumed bytes')
        actual={'bytes':nr,'sha256':raw_hash.hexdigest()}
        compressed={'bytes':nc,'sha256':compressed_hash.hexdigest()}
        io.require(io.exact(actual,{k:p[k] for k in ('bytes','sha256')})
            and io.exact(compressed,{k:cp[k] for k in ('bytes','sha256')}),
            'all original compressed and raw words hashed')
        io.require(word(os.fstat(fd))==before and io.stat_word(path)==before,
            'same inode/size/times before and after full original EOF')
        report={'raw':actual,'compressed':cp,'compressed_chunks':chunks,
            'raw_chunks':raw_chunks,'stream_block_bytes':R.STREAM_BYTES,
            'whole_raw_materialized':retain,'page_cache_advice':'none'}
        return report,(bytes(saved) if saved is not None else None)
    finally:os.close(fd)
