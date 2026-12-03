"""Replay the actual expiry decision and ABI against the locked Chrono oracle."""
import json
import subprocess

from datetime_order_custody import contract_for, digest, require, cloud_caller_projection


def qualify_order(root, build_dir, build, rustc, chrono, output, current):
    contract = contract_for(root)
    cloud_caller_projection(root, current)
    row = build["modules"]["datetime_order"]
    require(build["compiler_sha256"] == contract["compiler_sha256"]
            and build["toolchain"]["revision"] == contract["compiler_revision"],
            "order compiler differs")
    require(digest((root / "hia/datetime_order.hepta").read_bytes()) == contract["source"]
            and digest((root / "hia/datetime_order.rs").read_bytes()) == contract["transport"]
            and row["core_sha256"] == contract["core_sha256"]
            and row["source_sha256"] == contract["source"]["sha256"], "order source differs")
    archive = build_dir / "libcodex_hia_datetime_order.a"
    require(digest((build_dir / "datetime_order.o").read_bytes())["sha256"] == contract["object_sha256"]
            and digest(archive.read_bytes())["sha256"] == contract["archive_sha256"]
            and row["codex_link_abi"]["archive_sha256"] == contract["archive_sha256"],
            "order object or archive differs")
    corpus = (root / "hia/tests/datetime_order_cases.tsv").read_bytes()
    require(digest(corpus) == contract["input"], "order corpus differs")
    old = contract["cache_caller_splices"][1]["old"]
    new = contract["cache_caller_splices"][1]["new"]
    require(old.count("Utc::now()") == new.count("Utc::now()") == 1
            and new.endswith("        if expired {\n"), "order clock seam differs")
    old = old.replace("Utc::now()", "read_clock()")
    new = new.replace("Utc::now()", "read_clock()")
    source = r"""
use chrono::{DateTime,Utc};
use std::{cell::Cell,cmp::Ordering,io::{self,BufRead,Write}};
#[cfg(feature="hia-native")]
#[path=__TRANSPORT__] mod hia_datetime_order;
struct Payload { expires_at: DateTime<Utc> }
struct CacheFile { signed_payload: Payload }
#[derive(Debug)]
enum CacheLoadStatus { CacheParseFailed(String) }
thread_local! {
    static CLOCK: Cell<Option<(DateTime<Utc>,u32)>> = const { Cell::new(None) };
}
fn read_clock()->DateTime<Utc> {
    CLOCK.with(|c| {let (t,n)=c.get().unwrap(); c.set(Some((t,n+1))); t})
}
fn original(expires_at: DateTime<Utc>)->Result<bool,CacheLoadStatus> {
    let cache_file=CacheFile { signed_payload: Payload {expires_at} };
__OLD__
        return Ok(true);
    }
    Ok(false)
}
fn current(expires_at: DateTime<Utc>)->Result<bool,CacheLoadStatus> {
    let cache_file=CacheFile { signed_payload: Payload {expires_at} };
__NEW__
        return Ok(true);
    }
    Ok(false)
}
fn typed(s:i64,n:u64)->Option<DateTime<Utc>> {
    DateTime::from_timestamp(s,u32::try_from(n).ok()?)
}
fn main(){
    let mut out=io::BufWriter::new(io::stdout().lock());
    let mut cases=0usize; let mut checked=0usize; let mut reads=0usize;
    for line in io::stdin().lock().lines() {
        let line=line.unwrap(); let mut v=line.split_whitespace();
        let ls:i64=v.next().unwrap().parse().unwrap();
        let ln:u64=v.next().unwrap().parse().unwrap();
        let rs:i64=v.next().unwrap().parse().unwrap();
        let rn:u64=v.next().unwrap().parse().unwrap();
        assert!(v.next().is_none());
        let l=typed(ls,ln); let r=typed(rs,rn);
        let expected=l.zip(r).map(|(l,r)|l.cmp(&r));
        #[cfg(feature="hia-native")]
        let result=match (u32::try_from(ln),u32::try_from(rn)) {
            (Ok(ln),Ok(rn))=>hia_datetime_order::compare(ls,ln,rs,rn),_=>None
        };
        #[cfg(not(feature="hia-native"))]
        let result=expected;
        assert_eq!(result,expected);
        if let Some((l,r))=l.zip(r) {
            CLOCK.with(|c|c.set(Some((r,0))));
            let a=original(l).unwrap();
            assert_eq!(CLOCK.with(|c|c.get().unwrap().1),1);
            CLOCK.with(|c|c.set(Some((r,0))));
            let b=current(l).unwrap();
            assert_eq!(CLOCK.with(|c|c.get().unwrap().1),1);
            assert_eq!(a,b);
            checked+=1; reads+=2;
        }
        let (valid,word):(u64,i64)=match result {
            Some(Ordering::Less)=>(1,-1),Some(Ordering::Equal)=>(1,0),
            Some(Ordering::Greater)=>(1,1),None=>(0,0)
        };
        for x in [1u64,valid,word as u64] {out.write_all(&x.to_le_bytes()).unwrap();}
        cases+=1;
    }
    assert_eq!(cases,__CASES__);
    eprintln!("ORDER_REPLAY {} {} {}",cases,checked,reads);
}
"""
    source = source.replace("__TRANSPORT__",json.dumps(str(root / "hia/datetime_order.rs")))
    source = source.replace("__OLD__",old).replace("__NEW__",new).replace("__CASES__",str(contract["cases"]))
    path = output / "datetime-order-replay.rs"
    path.write_text(source)
    result = {}
    for mode in ("default","native"):
        exe = output / ("datetime-order-" + mode)
        command = [str(rustc),"--edition=2024",str(path),"--crate-name","datetime_order_replay",
                   "--extern","chrono="+str(chrono),"-L","dependency="+str(chrono.parent),"-o",str(exe)]
        if mode == "native":
            command += ["--cfg",'feature="hia-native"',"-L","native="+str(build_dir),"-l","static=codex_hia_datetime_order"]
        compiled = subprocess.run(command,capture_output=True,timeout=60)
        (output / (mode+"-order-compile.stdout")).write_bytes(compiled.stdout)
        (output / (mode+"-order-compile.stderr")).write_bytes(compiled.stderr)
        require(compiled.returncode == 0, "order replay compile failed: "+mode)
        ran = subprocess.run([str(exe)],input=corpus,capture_output=True,timeout=120)
        (output / (mode+"-order-output.bin")).write_bytes(ran.stdout)
        (output / (mode+"-order-run.stderr")).write_bytes(ran.stderr)
        require(ran.returncode == 0 and digest(ran.stdout) == contract["reference_output"],
                "order replay differs: "+mode)
        lines = ran.stderr.decode().splitlines()
        require(len(lines)==1 and lines[0].startswith("ORDER_REPLAY "), "order replay receipt missing")
        _,count,checked,reads = lines[0].split()
        require(int(count)==contract["cases"] and int(checked)>0 and int(reads)==2*int(checked),
                "order replay observations differ")
        result[mode] = {"command":command,"returncode":ran.returncode,"cases":int(count),
                        "typed_pairs":int(checked),"clock_reads":int(reads),"output":digest(ran.stdout)}
    require(result["default"]["typed_pairs"] == result["native"]["typed_pairs"],"typed inventories differ")
    return {"scope":"exact expiry fragments and typed native transport, not whole owner",
            "source":digest(path.read_bytes()),"modes":result}
