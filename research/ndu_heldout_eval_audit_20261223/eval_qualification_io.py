"""Bounded originals for this one14-case qualification, including its one symlink."""
import os
from pathlib import Path
import stat
import traceback
import zipfile

import eval_source as source
from eval_common import canonical, need, pack, sha

FILE_CAP=8*1024**2
TOTAL_CAP=64*1024**2
COUNT_CAP=512


class Originals:
    def __init__(self,root):
        self.root=Path(root)
        need(self.root.is_absolute() and self.root.resolve()==self.root and not self.root.exists()
             and not self.root.is_relative_to(source.ROOT) and not source.ROOT.is_relative_to(self.root),
             'Unique canonical qualification directory outside immutable source')
        self.root.mkdir(mode=0o700,parents=True,exist_ok=False)
        self.items={};self.rejects=[];self.rows=[];self.total=0
    def raw(self,name,raw):
        source.safe_relative(name)
        need(type(raw) is bytes and len(raw)<=FILE_CAP and name not in self.items,
             'Create-only bounded qualification original')
        need(len(self.items)<COUNT_CAP and self.total+len(raw)<=TOTAL_CAP,'Qualification writer budget')
        item=dict(bytes=len(raw),sha256=sha(raw))
        self.items[name]=dict(expected=item,completed=False);self.total+=len(raw)
        path=self.root/name
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        need(path.parent.resolve()==path.parent,'Canonical qualification parent')
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as f:
            need(f.write(raw)==len(raw),'No partial successful qualification write')
            f.flush();os.fsync(f.fileno())
        self.items[name]['completed']=True
        return dict(name=name,**item)
    def json(self,name,value):return self.raw(name,canonical(pack(value)))
    def reject(self,name,function,description):
        self.json('rejections/'+name+'.input.json',description)
        try:function()
        except (ValueError,KeyError,TypeError) as error:
            raw=''.join(traceback.TracebackException.from_exception(error,capture_locals=False).format()).encode()
            item=self.raw('rejections/'+name+'.traceback.original.txt',raw)
            row=dict(name=name,expected_rejection=True,type=type(error).__name__,traceback=item)
            self.rejects.append(row)
            return row
        raise AssertionError('Expected rejection did not occur: '+name)
    def case(self,name,value):
        need(type(value) is dict and value.get('passed') is True,'Explicit successful qualification case')
        item=self.json('cases/'+name+'.json',value)
        self.rows.append(dict(name=name,passed=True,original=item))


def inventory(writer):
    root=writer.root;items={};total=0;directories=0;directory_names=[]
    def walk_error(error):raise error
    for parent,children,files in os.walk(root,followlinks=False,onerror=walk_error):
        directories+=1;need(directories<=COUNT_CAP,'Qualification directory budget')
        directory_names.append(Path(parent).relative_to(root).as_posix())
        for name in list(children)+files:
            path=Path(parent)/name;info=path.lstat()
            if stat.S_ISDIR(info.st_mode):continue
            relative=path.relative_to(root).as_posix()
            source.safe_relative(relative)
            if stat.S_ISLNK(info.st_mode):
                need(path.resolve().is_relative_to(root),'Only internal synthetic symlink target')
                raw=os.readlink(path).encode('utf-8');kind='symlink-target-bytes'
                need(len(raw)<=8192,'Bounded exact symlink word')
            else:
                raw,_observed=source.read(path,FILE_CAP);kind='regular'
            need(len(items)<COUNT_CAP,'Full qualification file count')
            total+=len(raw);need(total<=TOTAL_CAP,'Full qualification original byte count')
            item=dict(kind=kind,bytes=len(raw),sha256=sha(raw),stat=source.stamp(info))
            if relative in writer.items:
                expected=writer.items[relative]
                item['writer_attempt_complete']=expected['completed'] and expected['expected']=={
                    k:item[k] for k in ('bytes','sha256')}
            else:item['retained_component_or_symlink_original']=True
            items[relative]=item
    missing=sorted(set(writer.items)-set(items))
    need(not missing and all(v.get('writer_attempt_complete',True) for v in items.values()),
         'Every writer original complete; full component failure prefixes also retained')
    return dict(files=items,file_count=len(items),original_bytes=total,
        directory_names=sorted(directory_names),directory_count=directories,
        all_actual_names_and_bytes_indexed=True,symlinks_record_target_bytes_not_followed=True)

def complete(writer,report):
    content=writer.json('QUALIFICATION_CONTENT.json',report)
    observed=inventory(writer)
    listing=writer.json('OUTPUT_INDEX.json',dict(schema='fixed-eval-reader-qualification-original-index-v1',**observed,
        excludes_this_index_and_later_terminal=True))
    terminal=writer.json('TERMINAL.private.json',dict(
        schema='fixed-eval-reader-qualification-terminal-v1',passed=report['passed'],
        checks=len(report['results']),content=content,index=listing,
        source_manifest_sha256=report['source_manifest_sha256'],
        actual_natural_data_or_model_read=False,real_process_exit_and_outer_logs_required=True))
    directory=os.open(writer.root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory)
    finally:os.close(directory)
    return terminal


def archive(writer):
    """One new full ZIP after terminal; native process logs are retained separately."""
    observed=inventory(writer)
    destination=writer.root.with_name(writer.root.name+'.originals.private.zip')
    fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w+b') as stream:
        with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,item in sorted(observed['files'].items()):
                path=writer.root/name
                raw=(os.readlink(path).encode('utf-8') if item['kind']=='symlink-target-bytes'
                     else source.read(path,FILE_CAP)[0])
                need(len(raw)==item['bytes'] and sha(raw)==item['sha256'],'Original stable while packaging')
                zi=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
                zi.create_system=3;zi.compress_type=zipfile.ZIP_DEFLATED
                zi.external_attr=((stat.S_IFLNK|0o777) if item['kind']=='symlink-target-bytes'
                                  else (stat.S_IFREG|0o600))<<16
                z.writestr(zi,raw)
        stream.flush();os.fsync(stream.fileno())
    raw,item=source.read(destination,TOTAL_CAP)
    with zipfile.ZipFile(destination) as z:
        need(z.testzip() is None and set(z.namelist())==set(observed['files'])
             and len(z.namelist())==observed['file_count'],'Complete archive CRC and namespace')
        for name,expected in observed['files'].items():
            body=z.read(name)
            need(len(body)==expected['bytes'] and sha(body)==expected['sha256'],'Every archive member original byte')
    after=inventory(writer);need(after==observed,'Every source-original/stat unchanged during packaging')
    return dict(archive=str(destination),bytes=len(raw),sha256=item['sha256'],
        members=observed['file_count'],original_bytes=observed['original_bytes'],
        all_member_CRC_SHA_namespace_and_local_bytes_checked=True,
        symlink_member_contains_exact_link_target_bytes=True,
        native_stdout_stderr_and_real_exit_are_separate_originals=True)
