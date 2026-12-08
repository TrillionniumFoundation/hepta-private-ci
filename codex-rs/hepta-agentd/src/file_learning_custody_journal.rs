//! Descriptor-relative original signature records. The path is rechecked as a
//! namespace binding; all record I/O remains on the originally opened root.
use super::*;
use std::io::{Read, Write};
use std::fs::File;
use rustix::fs::{Mode, OFlags};

pub(super) struct Journal {
    directory:File,
    path:PathBuf,
    identity:(u64,u64,u32),
    unavailable:std::sync::atomic::AtomicBool,
}
pub(super) struct Directory { file:File,name:String,identity:(u64,u64) }
pub(super) enum Operation { Existing(Directory), New(Directory) }
impl Journal {
    pub(super) fn from_open(directory:File,path:PathBuf,uid:u32) -> Result<Self> {
        let metadata=directory.metadata()?;
        if !metadata.is_dir() || metadata.permissions().mode() & 0o077!=0 || metadata.uid()!=uid {
            return Err("signature journal must share the private custody file owner".into());
        }
        let result=Self { identity:(metadata.dev(),metadata.ino(),uid),directory,path,unavailable:std::sync::atomic::AtomicBool::new(false) };
        result.current()?; Ok(result)
    }
    pub(super) fn current(&self) -> Result<()> {
        if self.unavailable.load(std::sync::atomic::Ordering::Acquire) { return Err("original signature journal requires explicit reopen after custody uncertainty".into()); }
        let result:Result<()>=(|| {
        let named=std::fs::symlink_metadata(&self.path)?;
        let held=self.directory.metadata()?;
        for metadata in [&named,&held] {
            if !metadata.is_dir() || metadata.file_type().is_symlink() || metadata.permissions().mode() & 0o077!=0
                || (metadata.dev(),metadata.ino(),metadata.uid())!=self.identity {
                return Err("original signature journal root was replaced or its custody changed".into());
            }
        }
        Ok(())
        })();
        if result.is_err() { self.unavailable.store(true,std::sync::atomic::Ordering::Release); }
        result
    }
    pub(super) fn operation(&self,name:&str) -> Result<Operation> {
        self.current()?;
        let created=match rustix::fs::mkdirat(&self.directory,name,Mode::RUSR|Mode::WUSR|Mode::XUSR) {
            Ok(())=>true,
            Err(rustix::io::Errno::EXIST)=>false,
            Err(error)=>return Err(error.into()),
        };
        let file:File=rustix::fs::openat(&self.directory,name,OFlags::RDONLY|OFlags::DIRECTORY|OFlags::NOFOLLOW|OFlags::CLOEXEC,Mode::empty())?.into();
        let metadata=file.metadata()?;
        if !metadata.is_dir() || metadata.uid()!=self.identity.2 || metadata.permissions().mode() & 0o077!=0 {
            return Err("original signature operation directory changed custody".into());
        }
        let directory=Directory { file,name:name.into(),identity:(metadata.dev(),metadata.ino()) };
        self.directory.sync_all()?; self.current_operation(&directory)?;
        Ok(if created { Operation::New(directory) } else { Operation::Existing(directory) })
    }
    fn current_operation(&self,directory:&Directory) -> Result<()> {
        let result:Result<()>=(|| {
        self.current()?;
        let named:File=rustix::fs::openat(&self.directory,directory.name.as_str(),OFlags::RDONLY|OFlags::DIRECTORY|OFlags::NOFOLLOW|OFlags::CLOEXEC,Mode::empty())?.into();
        for file in [&named,&directory.file] {
            let metadata=file.metadata()?;
            if (metadata.dev(),metadata.ino())!=directory.identity || metadata.uid()!=self.identity.2 || metadata.permissions().mode() & 0o077!=0 {
                return Err("original signature operation directory was replaced".into());
            }
        }
        Ok(())
        })();
        if result.is_err() { self.unavailable.store(true,std::sync::atomic::Ordering::Release); }
        result
    }
    pub(super) fn read(&self,directory:&Directory,name:&str,limit:usize) -> Result<Vec<u8>> {
        self.current_operation(directory)?;
        let file:File=rustix::fs::openat(&directory.file,name,OFlags::RDONLY|OFlags::NOFOLLOW|OFlags::CLOEXEC|OFlags::NONBLOCK,Mode::empty())?.into();
        let metadata=file.metadata()?;
        if !metadata.is_file() || metadata.nlink()!=1 || metadata.uid()!=self.identity.2
            || metadata.permissions().mode() & 0o077!=0 || metadata.len()>limit as u64 {
            return Err("original signature record is not a bounded private single-link file".into());
        }
        let mut bytes=Vec::new(); (&file).take(limit as u64+1).read_to_end(&mut bytes)?;
        if bytes.len()>limit { return Err("original signature record exceeded bound".into()); }
        file.sync_all()?; directory.file.sync_all()?; self.current_operation(directory)?;
        Ok(bytes)
    }
    pub(super) fn write_new(&self,directory:&Directory,name:&str,bytes:&[u8]) -> Result<()> {
        self.current_operation(directory)?;
        let mut file:File=rustix::fs::openat(&directory.file,name,OFlags::WRONLY|OFlags::CREATE|OFlags::EXCL|OFlags::NOFOLLOW|OFlags::CLOEXEC,Mode::RUSR|Mode::WUSR)?.into();
        file.write_all(bytes)?; file.sync_all()?; directory.file.sync_all()?; self.current_operation(directory)?;
        Ok(())
    }
}
