"""A seekable bounded sink: even ZipFile exception-close cannot grow past cap.

It accounts the file's high-water offset, not bytes repeatedly overwritten
when ZipFile patches headers. The underlying file is created once by caller.
No truncate, rename, unlink, second full archive, or format transformation.
"""
import os


class CappedFile:
    def __init__(self,file,cap):
        if type(cap) is not int or cap<0:raise ValueError('Exact nonnegative archive cap')
        self.file=file;self.cap=cap;self.high_water=os.fstat(file.fileno()).st_size
        self.write_calls=0;self.written_bytes=0
        if self.high_water>cap:raise ValueError('Initial archive exceeds its fixed cap')
    @property
    def name(self):return self.file.name
    @property
    def closed(self):return self.file.closed
    def tell(self):return self.file.tell()
    def seekable(self):return True
    def writable(self):return True
    def readable(self):return False
    def fileno(self):return self.file.fileno()
    def flush(self):return self.file.flush()
    def seek(self,offset,whence=os.SEEK_SET):
        current=self.tell()
        if whence==os.SEEK_SET:target=offset
        elif whence==os.SEEK_CUR:target=current+offset
        elif whence==os.SEEK_END:target=self.high_water+offset
        else:raise ValueError('Archive seek mode')
        if type(target) is not int or not 0<=target<=self.cap:
            raise ValueError('Archive seek stays within original byte cap')
        result=self.file.seek(target,os.SEEK_SET)
        if result!=target:raise OSError('Exact archive seek')
        return result
    def write(self,raw):
        size=len(raw);at=self.tell();end=at+size
        if type(at) is not int or at<0 or end>self.cap:
            raise ValueError('Archive write refused before fixed high-water cap')
        # Reserve before an underlying partial write/flush/error; never refund.
        self.high_water=max(self.high_water,end);self.write_calls+=1;self.written_bytes+=size
        n=self.file.write(raw)
        if n!=size:raise OSError('Complete bounded archive write')
        return n
