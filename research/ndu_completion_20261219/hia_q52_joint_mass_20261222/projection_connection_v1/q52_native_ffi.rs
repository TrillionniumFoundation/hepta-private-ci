//! Isolated qualification FFI. The safe adapter remains forbid(unsafe_code).
//! Derived from 6cd73156c4478ddf872007bfd3acf42b746107a6; no Cargo dependencies.
//! The full approved ELF is embedded by rustc only for byte equality, never rebuilt.
use std::ffi::{c_char, c_int, c_void, CString};
use std::fs::{self, File, Metadata, OpenOptions};
use std::io::{self, Read, Write};
use std::os::fd::{AsRawFd, IntoRawFd};
use std::os::unix::fs::{FileExt, MetadataExt, OpenOptionsExt};
use std::path::Path;
use std::thread::{self, ThreadId};
use crate::q52_joint_adapter::NativeFailure;
use crate::{emit, list, quoted};

pub const ELF: &str = "/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1/run_v1/build_inputs/libq52_four_mass.so";
pub const ELF_SHA: &str = "2da032e886cf3b5a34dc0629cfd7bcbc2805a4278084bddab633fae59e038c7d";
const EXPECTED: &[u8; 13728] = include_bytes!("/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1/run_v1/build_inputs/libq52_four_mass.so");
pub const EXECUTABLE: &str = "/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1/run_v1/execution_artifacts/q52_connection";
type Kernel = unsafe extern "C" fn(u64,u64,u64,u64) -> u64;
#[link(name = "c")]
unsafe extern "C" {
    fn dlopen(path: *const c_char, flags: c_int) -> *mut c_void;
    fn dlsym(handle: *mut c_void, symbol: *const c_char) -> *mut c_void;
    fn close(fd: c_int) -> c_int;
}
#[derive(Clone, Debug, PartialEq, Eq)]
struct Stamp {
    dev:u64, ino:u64, mode:u32, uid:u32, gid:u32, nlink:u64, size:u64,
    mtime:i64, mtime_nsec:i64, ctime:i64, ctime_nsec:i64,
}
fn stamp(m:&Metadata)->Stamp { Stamp { dev:m.dev(),ino:m.ino(),mode:m.mode(),
    uid:m.uid(),gid:m.gid(),nlink:m.nlink(),size:m.size(),mtime:m.mtime(),
    mtime_nsec:m.mtime_nsec(),ctime:m.ctime(),ctime_nsec:m.ctime_nsec() } }
impl Stamp {
    fn json(&self)->String {
        // Strings preserve all integral metadata, including nanoseconds.
        format!("[{},{},{},{},{},{},{},{},{},{},{}]",quoted(&self.dev.to_string()),
            quoted(&self.ino.to_string()),self.mode,self.uid,self.gid,self.nlink,
            quoted(&self.size.to_string()),quoted(&self.mtime.to_string()),
            quoted(&self.mtime_nsec.to_string()),quoted(&self.ctime.to_string()),
            quoted(&self.ctime_nsec.to_string()))
    }
}
#[derive(Clone, Debug, PartialEq, Eq)]
struct MapRow { start:u64,end:u64,perms:String,offset:u64,dev:String,ino:u64,path:String }
impl MapRow {
    fn json(&self)->String { format!(
        "{{\"start\":{},\"end\":{},\"perms\":{},\"offset\":{},\"dev\":{},\"ino\":{},\"path\":{}}}",
        quoted(&format!("{:x}",self.start)),quoted(&format!("{:x}",self.end)),
        quoted(&self.perms),quoted(&format!("{:x}",self.offset)),quoted(&self.dev),
        quoted(&self.ino.to_string()),quoted(&self.path)) }
}
#[derive(Default)]
pub struct Work {
    pub open_attempts:u16,pub open_returned:u16,pub checkpoints:u16,
    pub read_calls:u16,pub requested_bytes:u64,pub returned_bytes:u64,pub compared_bytes:u64,
    pub loads_started:u16,pub loads_returned:u16,pub symbol_lookups:u16,
    pub intents:u16,pub ffi_started:u16,pub ffi_returned:u16,pub close_return:Option<i32>,
    maps_started:u16,maps_returned:u16,maps_read_calls:u16,
    maps_requested_bytes:u64,maps_returned_bytes:u64,
}
pub struct Native {
    file:Option<File>,handle:*mut c_void,function:Option<Kernel>,original:Option<Stamp>,
    pub work:Work,pub first_error:Option<String>,pub cleanup_errors:Vec<String>,
    finished:bool,owner:ThreadId,maps_before:Vec<MapRow>,maps_loaded:Vec<MapRow>,maps_after:Vec<MapRow>,
    symbol_address:Option<u64>,
}
fn bad(s:&str)->io::Error { io::Error::other(s) }
impl Native {
    pub fn new()->Self { Self { file:None,handle:std::ptr::null_mut(),function:None,
        original:None,work:Work::default(),first_error:None,cleanup_errors:Vec::new(),
        finished:false,owner:thread::current().id(),maps_before:Vec::new(),
        maps_loaded:Vec::new(),maps_after:Vec::new(),symbol_address:None } }
    pub fn note(&mut self,s:String) {
        if self.first_error.is_none() { self.first_error=Some(s); }
        else if self.cleanup_errors.len()<4 { self.cleanup_errors.push(s); }
    }
    fn checkpoint(&mut self)->io::Result<()> {
        if self.work.checkpoints>=3 || fs::canonicalize(ELF)?!=Path::new(ELF) {
            return Err(bad("three_canonical_ELF_checkpoints"));
        }
        let f=self.file.as_ref().ok_or_else(||bad("ELF_fd_missing"))?;
        let before=stamp(&f.metadata()?);
        let named=fs::symlink_metadata(ELF)?;
        if !named.is_file() || named.nlink()!=1 || before!=stamp(&named)
            || self.original.as_ref()!=Some(&before) || before.size!=13728 {
            return Err(bad("ELF_fd_path_identity"));
        }
        let mut bytes=[0u8;13728]; let mut at=0usize;
        while at<bytes.len() {
            let n=bytes.len()-at;
            if self.work.read_calls>=32 || self.work.requested_bytes+n as u64>41187 {
                return Err(bad("ELF_read_cap"));
            }
            self.work.read_calls+=1;self.work.requested_bytes+=n as u64;
            let got=f.read_at(&mut bytes[at..],at as u64)?;
            self.work.returned_bytes+=got as u64;
            if got==0 { return Err(bad("ELF_short_read")); }
            at+=got;
        }
        if self.work.read_calls>=32 || self.work.requested_bytes+1>41187 {
            return Err(bad("ELF_EOF_cap"));
        }
        let mut tail=[0u8;1];
        self.work.read_calls+=1;self.work.requested_bytes+=1;
        let extra=f.read_at(&mut tail,13728)?;
        self.work.returned_bytes+=extra as u64;
        if extra!=0 { return Err(bad("ELF_trailing_byte")); }
        self.work.compared_bytes+=13728;
        if &bytes!=EXPECTED || stamp(&f.metadata()?)!=before
            || stamp(&fs::symlink_metadata(ELF)?)!=before {
            return Err(bad("ELF_full_bytes_or_metadata"));
        }
        self.work.checkpoints+=1;Ok(())
    }
    fn maps(&mut self)->io::Result<Vec<MapRow>> {
        if self.work.maps_started>=3 { return Err(bad("three_maps_observations")); }
        self.work.maps_started+=1;
        let mut f=File::open("/proc/self/maps")?;
        let mut bytes=Vec::new();
        let observation=(||->io::Result<Vec<MapRow>> {
            let mut block=[0u8;4096];
            loop {
                if self.work.maps_read_calls>=96 || bytes.len()>65536 {
                    return Err(bad("maps_read_cap"));
                }
                let amount=(65537-bytes.len()).min(block.len());
                self.work.maps_read_calls+=1;
                self.work.maps_requested_bytes+=amount as u64;
                let n=f.read(&mut block[..amount])?;
                self.work.maps_returned_bytes+=n as u64;
                if n==0 { break; }
                bytes.extend_from_slice(&block[..n]);
            }
            let text=std::str::from_utf8(&bytes).map_err(|_|bad("maps_UTF8"))?;
            if !text.ends_with('\n') { return Err(bad("maps_final_LF")); }
            let mut result=Vec::new();
            let lines:Vec<_>=text.lines().collect();
            if lines.len()>256 { return Err(bad("maps_line_cap")); }
            for line in lines {
                let fields:Vec<_>=line.split_whitespace().collect();
                if fields.len()<5 || fields.len()>6 { return Err(bad("maps_exact_fields")); }
                if fields.len()==5 || fields[5].starts_with('[') { continue; }
                let path=fields[5];
                if path.len()>1024 || ![ELF,EXECUTABLE,
                    "/usr/lib/x86_64-linux-gnu/libc.so.6",
                    "/usr/lib/x86_64-linux-gnu/libm.so.6",
                    "/usr/lib/x86_64-linux-gnu/libgcc_s.so.1",
                    "/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2"].contains(&path) {
                    return Err(bad("mapped_file_not_in_pinned_runtime"));
                }
                let (a,b)=fields[0].split_once('-').ok_or_else(||bad("maps_range"))?;
                let hex=|s:&str|u64::from_str_radix(s,16).map_err(|_|bad("maps_hex"));
                let ino=fields[4].parse::<u64>().map_err(|_|bad("maps_inode"))?;
                let row=MapRow{start:hex(a)?,end:hex(b)?,perms:fields[1].to_owned(),
                    offset:hex(fields[2])?,dev:fields[3].to_owned(),ino,path:path.to_owned()};
                if row.start>=row.end || row.perms.len()!=4
                    || row.perms.as_bytes()[1]==b'w' && row.perms.as_bytes()[2]==b'x' {
                    return Err(bad("maps_segment_contract"));
                }
                let m=fs::symlink_metadata(path)?;
                let (major,minor)=row.dev.split_once(':').ok_or_else(||bad("maps_device"))?;
                let major=hex(major)?;let minor=hex(minor)?;let dev=m.dev();
                let actual_major=((dev>>8)&0xfff)|((dev>>32)&0xfffff000);
                let actual_minor=(dev&0xff)|((dev>>12)&0xffffff00);
                if !m.is_file() || m.ino()!=ino || (major,minor)!=(actual_major,actual_minor)
                    || fs::canonicalize(path)?!=Path::new(path) {
                    return Err(bad("mapped_file_path_identity"));
                }
                result.push(row);
            }
            Ok(result)
        })();
        // A close failure is recorded even if parsing/read already failed; never retry.
        let closed=unsafe { close(f.into_raw_fd()) };
        if closed!=0 {
            self.cleanup_errors.push("maps_close_failed_no_retry".to_owned());
        }
        let result=observation?;
        if closed!=0 { return Err(bad("maps_close_failed_no_retry")); }
        self.work.maps_returned+=1;Ok(result)
    }
    pub fn load(&mut self)->io::Result<()> {
        if std::env::var_os("LD_PRELOAD").filter(|s|!s.is_empty()).is_some()
            || std::env::var_os("LD_LIBRARY_PATH").filter(|s|!s.is_empty()).is_some()
            || fs::canonicalize(std::env::current_exe()?)?!=Path::new(EXECUTABLE) {
            return Err(bad("fixed_loader_environment_and_executable"));
        }
        if &EXPECTED[..6]!=b"\x7fELF\x02\x01" ||
            u16::from_le_bytes([EXPECTED[16],EXPECTED[17]])!=3 ||
            u16::from_le_bytes([EXPECTED[18],EXPECTED[19]])!=62 {
            return Err(bad("ELF64_LE_DYN_x86_64"));
        }
        self.maps_before=self.maps()?;
        if self.maps_before.iter().any(|r|r.path==ELF) {
            return Err(bad("ELF_was_already_loaded"));
        }
        self.work.open_attempts+=1;
        let file=OpenOptions::new().read(true).custom_flags(0o400000|0o2000000).open(ELF)?;
        self.work.open_returned+=1;self.file=Some(file);
        let m=self.file.as_ref().ok_or_else(||bad("ELF_fd_missing"))?.metadata()?;
        if !m.is_file() || m.nlink()!=1 || m.len()!=13728 {
            return Err(bad("ordinary_single_ELF"));
        }
        self.original=Some(stamp(&m));self.checkpoint()?;
        let path=CString::new(format!("/proc/self/fd/{}",self.file.as_ref().unwrap().as_raw_fd()))
            .map_err(|_|bad("loader_fd_name"))?;
        self.work.loads_started+=1;
        // SAFETY: exact Root-accepted bytes, fixed Linux SysV scalar ABI. This
        // loader qualification is new even if the source host already ran the ELF.
        self.handle=unsafe { dlopen(path.as_ptr(),2) }; // RTLD_NOW | RTLD_LOCAL.
        if self.handle.is_null() { return Err(bad("dlopen_null")); }
        self.work.loads_returned+=1;self.work.symbol_lookups+=1;
        let name=b"q52_four_mass_admit_v1\0";
        let address=unsafe { dlsym(self.handle,name.as_ptr().cast()) };
        if address.is_null() { return Err(bad("dlsym_null")); }
        self.symbol_address=Some(address as usize as u64);
        self.maps_loaded=self.maps()?;
        let old:Vec<_>=self.maps_loaded.iter().filter(|r|r.path!=ELF).cloned().collect();
        if old!=self.maps_before { return Err(bad("loader_changed_pinned_runtime_maps")); }
        let symbol=self.symbol_address.unwrap_or(0);
        if !self.maps_loaded.iter().any(|r|r.path==ELF && r.perms.as_bytes()[2]==b'x'
            && r.start<=symbol && symbol<r.end) {
            return Err(bad("symbol_not_in_exact_ELF_executable_mapping"));
        }
        self.checkpoint()?;
        self.function=Some(unsafe { std::mem::transmute::<*mut c_void,Kernel>(address) });
        Ok(())
    }
    pub fn call(&mut self,id:&str,args:[u64;4],out:&mut impl Write)->Result<u64,NativeFailure> {
        let outcome=(||->io::Result<u64>{
            if self.finished || self.first_error.is_some() || thread::current().id()!=self.owner
                || self.work.ffi_started>=19 { return Err(bad("fixed_19_native_calls")); }
            let function=self.function.ok_or_else(||bad("native_function_missing"))?;
            self.work.intents+=1;
            emit(out,&format!(
                "{{\"schema\":\"hepta.q52-connect.ffi-intent.v1\",\"id\":{},\"call\":{},\"arguments\":{}}}",
                quoted(id),self.work.intents,list(args.iter().map(|v|quoted(&v.to_string())))))?;
            self.work.ffi_started+=1;
            // SAFETY: solely the bound shared-object symbol; no synthetic callback.
            let value=unsafe { function(args[0],args[1],args[2],args[3]) };
            self.work.ffi_returned+=1;
            emit(out,&format!(
                "{{\"schema\":\"hepta.q52-connect.ffi-return.v1\",\"id\":{},\"call\":{},\"status\":{}}}",
                quoted(id),self.work.ffi_returned,quoted(&value.to_string())))?;
            Ok(value)
        })();
        match outcome {
            Ok(v)=>Ok(v),
            Err(e)=>{self.note(e.to_string());Err(NativeFailure::NotReturnedOrUnproved)}
        }
    }
    pub fn finish(&mut self)->io::Result<()> {
        if self.finished { return Err(bad("finish_once")); }
        self.finished=true;self.function=None;
        let observed=if self.file.is_some(){self.checkpoint()}else{Ok(())};
        if let Err(e)=observed { self.note(e.to_string()); }
        let maps=self.maps();
        match maps {
            Ok(rows)=>{
                self.maps_after=rows;
                let old:Vec<_>=self.maps_after.iter().filter(|r|r.path!=ELF).cloned().collect();
                if old!=self.maps_before { self.note("mapped_runtime_changed".to_owned()); }
                if !self.maps_loaded.is_empty() && self.maps_after!=self.maps_loaded {
                    self.note("loaded_ELF_or_runtime_mappings_changed".to_owned());
                }
                if self.work.loads_returned==1 {
                    let symbol=self.symbol_address.unwrap_or(0);
                    let found=self.maps_after.iter().any(|r|r.path==ELF &&
                        r.perms.as_bytes()[2]==b'x' && r.start<=symbol && symbol<r.end);
                    if !found { self.note("symbol_not_in_exact_ELF_executable_mapping".to_owned()); }
                }
            }
            Err(e)=>self.note(e.to_string()),
        }
        if let Some(file)=self.file.take() {
            let result=unsafe{close(file.into_raw_fd())};
            self.work.close_return=Some(result);
            if result!=0 { self.note("ELF_close_failed_no_retry".to_owned()); }
        }
        if self.first_error.is_some() || !self.cleanup_errors.is_empty() {
            return Err(bad("native_identity_or_cleanup_failed"));
        }
        Ok(())
    }
    pub fn ledger(&self)->String {
        let w=&self.work;
        format!(concat!(
            "{{\"schema\":\"hepta.q52-connect.native-ledger.v1\",\"ELF\":{},\"ELF_bytes\":13728,\"ELF_sha256\":{},",
            "\"ABI\":\"SysV AMD64 (u64,u64,u64,u64)->u64\",\"stamp\":{},\"symbol_address\":{},",
            "\"work\":{{\"open_attempts\":{},\"open_returned\":{},\"checkpoints\":{},",
            "\"read_calls\":{},\"requested_bytes\":{},\"returned_bytes\":{},\"compared_bytes\":{},",
            "\"loads_started\":{},\"loads_returned\":{},\"symbol_lookups\":{},",
            "\"intents\":{},\"ffi_started\":{},\"ffi_returned\":{},\"close_return\":{},",
            "\"maps_started\":{},\"maps_returned\":{},\"maps_read_calls\":{},",
            "\"maps_requested_bytes\":{},\"maps_returned_bytes\":{}}},",
            "\"maps_before\":{},\"maps_loaded\":{},\"maps_after\":{},\"first_error\":{},\"cleanup_errors\":{},",
            "\"no_dlclose\":true,\"physical_price\":null}}"),
            quoted(ELF),quoted(ELF_SHA),self.original.as_ref().map(|s|s.json()).unwrap_or_else(||"null".into()),
            self.symbol_address.map(|v|quoted(&format!("{:x}",v))).unwrap_or_else(||"null".into()),
            w.open_attempts,w.open_returned,w.checkpoints,w.read_calls,w.requested_bytes,
            w.returned_bytes,w.compared_bytes,w.loads_started,w.loads_returned,w.symbol_lookups,
            w.intents,w.ffi_started,w.ffi_returned,w.close_return.map(|v|v.to_string()).unwrap_or_else(||"null".into()),
            w.maps_started,w.maps_returned,w.maps_read_calls,w.maps_requested_bytes,w.maps_returned_bytes,
            list(self.maps_before.iter().map(|r|r.json())),list(self.maps_loaded.iter().map(|r|r.json())),list(self.maps_after.iter().map(|r|r.json())),
            self.first_error.as_ref().map(|s|quoted(s)).unwrap_or_else(||"null".into()),
            list(self.cleanup_errors.iter().map(|s|quoted(s))))
    }
}
