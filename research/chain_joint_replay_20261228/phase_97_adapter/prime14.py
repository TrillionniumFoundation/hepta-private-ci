"""Positive local-only helper for the fixed 660e56d build. Run inside a new private directory."""
from hashlib import sha256
from pathlib import Path
import json,os,shutil,stat,subprocess

_CLI="7081e8e6cdc891adb4bc75c628a400ecaa45bf7e13ca3c53c76dde6fc4c5502f"
_RUST="cef7c695ba6184102691b5e1989549ba3bedf9ddf33b5611076561019f43e3d1"
_CHAIN="660e56ddb933c9a30740599d86ea932d07dc6f5e"
_LIBS={"trnm_pon_node":"6ae0ce073d474b26","serde_json":"84bdf67e8a4f8ab2",
       "hex":"2fc7d26d85c71ab4","sha2":"c796968df0a9f9dc"}


def _v14check(value,msg):
    if not value:
        raise ValueError("local bootstrap: "+msg)


def _v14sha(raw):
    return sha256(raw).hexdigest()


def _v14save(p,raw):
    with p.open("xb") as f:
        f.write(raw)


def _v14owner(path):
    q=path.lstat()
    _v14check(path.resolve(strict=True)==path and path.is_dir() and q.st_uid==os.getuid()
              and stat.S_IMODE(q.st_mode)==0o700,"private canonical root")


def _v14binary(cli):
    _v14check(cli.name=="trnm-pon-node" and cli.parent.name=="debug" and cli.resolve(strict=True)==cli
              and cli.stat().st_size==52353544 and _v14sha(cli.read_bytes())==_CLI,"original Cargo binary")


def _v14status(raw,context,action,height,active):
    value=json.loads(raw)
    _v14check(value["pq_application_context"]==context and value["production_activation"] is False
              and value["local_owner_only"] is True and value["whole_node_rollback_protection"] is False
              and value["clock_scope"]=="local-wall","owner scope")
    r=value["result"]
    _v14check(r["block"]==context["block"],"block")
    if action=="submit":
        s=r["state"]
        _v14check(s["tip"]==r["block"] and s["height"]==s["generation"]==height and
                  s["stored_blocks"]==height+1 and s["production_activation"] is False,
                  "first real activation")
        return s["tip"]
    _v14check(r["generation"]==r["active_tip_height"]==height and r["stored_exact"] is active
              and r["active_chain_member"] is active and r["local_target_only"] is True and
              r["accepted_task"] is None and all(r[k] is False for k in
              ("confirmation_authority","execution_authority","finality_authority",
               "global_absence_authority","production_activation")),"status scope")
    if active:
        _v14check(r["active_tip"]==r["block"] and r["active_depth"]==0 and r["block_height"]==height,"tip")
    else:
        _v14check(r["active_tip"]!=r["block"] and r["active_depth"] is None and r["block_height"] is None,
                  "not admitted yet")
    return r["active_tip"]


def prime14(root,fixture,cli,manifest_sha256,helper_bytes):
    """The caller supplies only trusted local directories and an independently pinned export digest.
    Require a new 0700 root. Return the fresh receiver path and a public summary.
    """
    root,fixture,cli=map(Path,(root,fixture,cli))
    _v14owner(root)
    _v14binary(cli)
    _v14check(not any(root.iterdir()) and fixture.resolve(strict=True)==fixture,"fresh root")
    _v14check(_v14sha(helper_bytes)==_RUST,"fixed helper")
    data=(fixture/"manifest.json").read_bytes()
    _v14check(_v14sha(data)==manifest_sha256 and len(data)==1507,"new export")
    m=json.loads(data)
    case=m["cases"][0]
    _v14check(m["chain_source"]==_CHAIN and m["public_test_material"] is True and
              m["target_admitted"] is False and m["production_activation"] is False
              and case["name"]=="task" and case["expected_success"] is True,"public development action")
    task=(fixture/"task"/"packet.bin").read_bytes()
    conf=(fixture/"application.json").read_bytes()
    _v14check(len(task)==57412 and task.startswith(b"PQP6") and _v14sha(task)==case["packet_sha256"]
              and _v14sha(conf)==m["configuration_sha256"],"immutable public inputs")
    donor=fixture/"task"/"receiver"
    _v14check(donor.resolve(strict=True)==donor and (donor/"native.sqlite").is_file()
              and all(p.is_dir() or p.is_file() for p in donor.rglob("*"))
              and not any(p.is_symlink() for p in donor.rglob("*")),"plain public owner copy")
    def image(p):
        return {str(x.relative_to(p)):_v14sha(x.read_bytes()) for x in p.rglob("*") if x.is_file()}
    initial=image(donor)
    shutil.copytree(donor,root/"source")
    _v14check(image(root/"source")==initial,"copied template")
    for name,b in (("prefix14.rs",helper_bytes),("manifest.sha256",manifest_sha256.encode()),
                   ("application.json",conf),("task.bin",task),("manifest.json",data)):
        _v14save(root/name,b)
    deps=cli.parent/"deps"
    args=["rustc","--edition=2021","-C","debuginfo=0","-L","dependency="+str(deps)]
    libraries={}
    for crate,h in _LIBS.items():
        lib=deps/("lib"+crate+"-"+h+".rlib")
        _v14check(lib.is_file(),"compiled library "+crate)
        libraries[lib.name]=_v14sha(lib.read_bytes())
        args.extend(["--extern",crate+"="+str(lib)])
    args.extend(["prefix14.rs","-o","prefix14"])
    subprocess.run(args,cwd=root,check=True,timeout=180)
    receipt=subprocess.run([str(root/"prefix14")],cwd=root,check=True,stdout=subprocess.PIPE,timeout=120)
    _v14save(root/"bootstrap.json",receipt.stdout)
    info=json.loads(receipt.stdout)
    prefix=(root/"prefix.bin").read_bytes()
    _v14check(info["source"]==_CHAIN and info["manifest_sha256"]==manifest_sha256 and
              info["task_block"]==case["target_block"] and info["task_sha256"]==_v14sha(task)
              and info["receiver_height"]==0 and info["source_height"]==1 and
              info["admissions_by_helper"]==0 and info["production"] is False and
              info["prefix_bytes"]==len(prefix) and info["prefix_sha256"]==_v14sha(prefix)
              and info["fresh_tip"]==m["genesis"],"owner initialized empty")
    receiver=root/"receiver"
    outputs=[]
    for i,(action,raw,height,active) in enumerate([("packet-status",prefix,0,False),
            ("submit",prefix,1,True),("packet-status",prefix,1,True),("packet-status",task,1,False)]):
        _v14binary(cli)
        cmd=[str(cli),action,"--development","--store",str(receiver),"--workers","1","--packet-stdin",
             "--pq-application-config",str(root/"application.json"),"--pq-application-config-sha256",_v14sha(conf)]
        b=subprocess.run(cmd,cwd=root,input=raw,stdout=subprocess.PIPE,check=True,timeout=120).stdout
        _v14save(root/f"init-{i}.json",b)
        context={k:m[k] for k in ("network","parameters","genesis","configuration_sha256","network_policy")}
        context.update(schema="native-pq-application-local-observation-v1",profile=m["application_profile"],
                       owner_profile="network_v2",packet_sha256=_v14sha(raw),
                       block=info["prefix_block"] if i<3 else case["target_block"])
        tip=_v14status(b,context,action,height,active)
        _v14check(tip==(m["genesis"] if i==0 else info["prefix_block"]),"prefix is exact parent")
        outputs.append(dict(index=i,action=action,bytes=len(b),sha256=_v14sha(b)))
    _v14check(initial==image(donor),"starting template unchanged")
    _v14binary(cli)
    result=dict(bootstrap=info,bootstrap_sha256=_v14sha(receipt.stdout),outputs=outputs,libraries=libraries,
                helper_source_sha256=_RUST,helper_binary_sha256=_v14sha((root/"prefix14").read_bytes()),
                cli_sha256=_CLI,template_files=len(initial),template_unchanged=True,template_copied_for_readback=True,
                target_owner_copied=False,prefix_submits=1,task_submits=0,production=False)
    _v14save(root/"prime.json",json.dumps(result,sort_keys=True,indent=2).encode()+b"\n")
    return receiver,result
