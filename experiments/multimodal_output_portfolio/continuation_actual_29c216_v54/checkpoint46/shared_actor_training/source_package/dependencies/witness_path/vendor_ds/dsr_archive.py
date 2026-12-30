"""Exact 432bec segmented input class with DS paths; shared reader_io stays original."""
from pathlib import Path
import stat,struct,zipfile
from reader_io import Archive,require,same,safe_name,MEMBER_COUNT_CAP,MEMBER_CAP
class SegmentedArchive(Archive):
    """Only the new producer is segmented; historical Archive remains exact."""
    def __init__(self,path,expected,report,check):
        from dsr_segmented_reader import SegmentedReader,ordinary_zip_tail,FORMAT
        from dsr_storage_contract import LAYOUT
        require(str(path)==LAYOUT['producer_archive']==expected['path'],
            'Fixed physical manifest path, never a segment masquerading as a ZIP')
        self.path,self.check=Path(path),check;self.report=report
        self.used=set();self.hashes={};self.closed=False;self.z=None;self.f=None
        try:
            self.f=SegmentedReader(expected,LAYOUT['producer_archive_parts'],LAYOUT['producer_archive_cap'],check)
            self.manifest=self.f.manifest;self.manifest_raw=self.f.manifest_raw
            self.z=zipfile.ZipFile(self.f);infos=self.z.infolist()
            require(0<len(infos)<=MEMBER_COUNT_CAP and not self.z.comment,'Whole finite segmented ZIP namespace')
            self.logical_tail=ordinary_zip_tail(self.f,len(infos));self.infos={};next_offset=0
            for info in infos:
                check();name=safe_name(info.filename)
                require(name not in self.infos and not info.is_dir() and not info.flag_bits&9
                    and info.compress_type==zipfile.ZIP_STORED and info.file_size==info.compress_size
                    and info.file_size<=MEMBER_CAP and stat.S_IFMT(info.external_attr>>16) in (0,stat.S_IFREG)
                    and info.header_offset==next_offset and not info.comment and len(info.extra)<=28,
                    'Contiguous ordinary stored members; no encryption, descriptor, duplicate or hole')
                self.f.seek(next_offset);head=struct.unpack('<4s5H3I2H',self.f.read(30))
                encoded=name.encode('utf8' if info.flag_bits&0x800 else 'ascii')
                require(head[0]==b'PK\x03\x04' and head[2]==info.flag_bits and head[3]==0
                    and head[6]==info.CRC and head[7]==head[8]==0xffffffff
                    and head[9]==len(encoded)<=512 and head[10]==20
                    and self.f.read(head[9])==encoded,'Exact force-ZIP64 local header and complete name')
                extra=struct.unpack('<HHQQ',self.f.read(20))
                require(extra==(1,16,info.file_size,info.compress_size),'Exact local size extension')
                next_offset+=30+head[9]+head[10]+info.file_size;self.infos[name]=info
            require(next_offset==self.logical_tail['central_directory_offset']
                and list(self.infos)==sorted(self.infos),'Every local byte ends at the exact central directory')
            fields={'format','path','bytes','sha256','manifest','parts','members','member_count','passed',
                'full_member_sha_and_eof_crc_checked','compression','write_cap','write_high_water',
                'all_writes_including_exception_close_bounded','single_disk_logical_zip',
                'physical_segment_count','third_full_archive_created','storage_after_archive'}
            require(type(report) is dict and set(report)==fields and report['format']==FORMAT
                and same({k:report[k] for k in expected},expected)
                and same(report['parts'],self.manifest['parts'])
                and type(report['member_count']) is int and report['member_count']==len(infos)
                and report['passed'] is True and report['full_member_sha_and_eof_crc_checked'] is True
                and report['compression']=='ZIP_STORED' and report['single_disk_logical_zip'] is True
                and type(report['physical_segment_count']) is int and report['physical_segment_count']==2
                and report['third_full_archive_created'] is False
                and type(report['write_cap']) is int and report['write_cap']==LAYOUT['producer_archive_cap']
                and type(report['write_high_water']) is int and report['write_high_water']==expected['bytes']
                and report['all_writes_including_exception_close_bounded'] is True
                and type(report['members']) is dict and set(report['members'])==set(self.infos),
                'Exact complete logical archive report, manifest and two physical parts')
            total=0
            for name in self.infos:
                check();wanted=report['members'][name]
                require(type(wanted) is dict and set(wanted)=={'bytes','sha256'}
                    and type(wanted['bytes']) is int and type(wanted['sha256']) is str,
                    'Strict whole-member descriptor')
                value=self._stream_pin(name);require(value==wanted,'Every original member SHA/CRC/EOF')
                self.hashes[name]=value;total+=value['bytes']
            require(total<=50<<30 and expected['bytes']<=total+1172*len(infos)+98,
                'Complete expanded original body and independent finite ZIP format bound')
            self.expanded_bytes=total;self.stable()
        except BaseException as primary:
            if self.z is not None:
                try:self.z.close()
                except BaseException as closing:primary.add_note('ZIP original close: '+repr(closing))
            if self.f is not None:
                try:self.f.close(check_stable=False)
                except BaseException as closing:primary.add_note('Logical original close: '+repr(closing))
            raise
    def stable(self):self.f.stable()
    def close(self):
        if self.closed:return
        error=None
        try:
            self.stable()
        except BaseException as exc:error=exc
        finally:
            for obj in (self.z,self.f):
                if obj is None:continue
                try:obj.close()
                except BaseException as exc:
                    if error is None:error=exc
                    else:error.add_note('Additional original close: '+repr(exc))
            self.closed=True
        if error is not None:raise error
