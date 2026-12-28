"""Standard-library bootstrap copied into a frozen standalone HAR payload.

Importing this file performs no model execution, network access, or allocation.
"""

import argparse
import base64
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tarfile
import time
import traceback
import zlib


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            value.update(block)
    return value.hexdigest()


def relative_path(name):
    if not isinstance(name, str) or not name or "\\" in name:
        raise ValueError("Invalid packaged relative path")
    if PurePosixPath(name).is_absolute() or any(part in ("", ".", "..") for part in name.split("/")):
        raise ValueError("Packaged paths must stay within the task-owned tree")
    return Path(*PurePosixPath(name).parts)


def save_json(path, value):
    data = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    temporary = path.with_name(path.name + ".partial")
    temporary.write_bytes(data)
    temporary.replace(path)


def import_entry(path, name):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    sys.modules[name] = module
    specification.loader.exec_module(module)
    return module


def restore(bundle, root):
    root.mkdir(parents=True, exist_ok=False)
    for name, item in bundle["files"].items():
        content = item["content"].encode("utf-8")
        if len(content) != item["bytes"] or digest(content) != item["sha256"]:
            raise ValueError("Packaged source identity mismatch: " + name)
        destination = root / relative_path(name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    for name, item in bundle["files"].items():
        if file_digest(root / relative_path(name)) != item["sha256"]:
            raise ValueError("Restored source identity mismatch: " + name)


def dataset_prepare(bundle, source, owned, receipt, started):
    frozen = json.loads((source / "dataset/dataset_manifest.json").read_text())
    tick = time.perf_counter()
    preparation = import_entry(source / "dataset/prepare_uci_har.py", "hcsn_har_dataset_preparation")
    receipt["phases_seconds"]["dataset_module_import"] = time.perf_counter() - tick
    tick = time.perf_counter()
    actual = preparation.prepare(argparse.Namespace(
        cache_dir=owned / "source_cache", output_dir=owned / "prepared_dataset",
        expected_outer_sha256=frozen["source"]["outer_archive"]["sha256"],
    ))
    receipt["phases_seconds"]["official_download_parse_and_package"] = time.perf_counter() - tick
    tick = time.perf_counter()
    for field in ["outer_archive", "inner_archive", "used_members"]:
        if actual["source"][field] != frozen["source"][field]:
            raise ValueError("Downloaded source differs from frozen dataset identity: " + field)
    if actual["arrays"] != frozen["arrays"] or actual["splits"] != frozen["splits"]:
        raise ValueError("Prepared arrays differ from the frozen public dataset")
    package = owned / "prepared_dataset" / actual["package"]["file"]
    if actual["package"] != frozen["package"] or file_digest(package) != frozen["package"]["sha256"]:
        raise ValueError("Prepared package differs from the frozen package identity")
    receipt["phases_seconds"]["prepared_dataset_identity_check"] = time.perf_counter() - tick
    receipt["prepared_dataset_manifest_sha256"] = file_digest(owned / "prepared_dataset/dataset_manifest.json")
    receipt["package_sha256"] = file_digest(package)
    if time.perf_counter() - started >= bundle["science_budget_seconds"]:
        raise TimeoutError("The shared science budget was exhausted during preparation")
    return package


def archive_outputs(destination, output, owned, source_manifest, status):
    """Preserve all available task outputs, never source archives or the dataset NPZ."""
    selected = []
    if output.exists():
        for path in sorted(output.rglob("*")):
            if path.is_symlink():
                raise ValueError("Unexpected symlink in task output")
            if path.is_file():
                selected.append(("results/" + path.relative_to(output).as_posix(), path))
    for name in ["preparation_receipt.json", "prepared_dataset/dataset_manifest.json"]:
        path = owned / name
        if path.is_file():
            selected.append(("preparation/" + Path(name).name, path))
    manifest = {"schema": "hcsn.har.output-archive.v1", "wrapper_status": status,
                "source_files": source_manifest, "files": [
                    {"path": name, "bytes": path.stat().st_size, "sha256": file_digest(path)}
                    for name, path in selected
                ]}
    encoded = (json.dumps(manifest, indent=2) + "\n").encode()
    temporary = destination.with_name(destination.name + ".partial")
    with temporary.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                member = tarfile.TarInfo("artifact_manifest.json")
                member.size, member.mode, member.mtime = len(encoded), 0o600, 0
                archive.addfile(member, io.BytesIO(encoded))
                for name, path in selected:
                    member = tarfile.TarInfo(name)
                    member.size, member.mode, member.mtime = path.stat().st_size, 0o600, 0
                    with path.open("rb") as content:
                        archive.addfile(member, content)
    temporary.replace(destination)
    return manifest


def run_payload(encoded, expected_payload_sha256):
    started = time.perf_counter()
    sys.dont_write_bytecode = True
    work = Path.cwd().resolve()
    receipt_path = work / "har_wrapper_receipt.json"
    receipt = {"schema": "hcsn.har.wrapper-receipt.v1", "status": "restoring",
               "payload_sha256": expected_payload_sha256, "phases_seconds": {},
               "outer_file_observation": {"status": "unavailable", "reason": "__file__ absent or not a regular file"},
               "source_identity_binding": "Official controller frozen-source SHA256 and the embedded payload SHA256; optional outer-file metadata is observational",
               "provider": "colab", "automatic_retries": 0, "scientific_execution_started": False,
               "failure": None, "archive_failure": None}
    outer_file = globals().get("__file__")
    if isinstance(outer_file, str):
        try:
            candidate = Path(outer_file)
            if candidate.is_file():
                receipt["outer_file_observation"] = {
                    "status": "observed-regular-file", "bytes": candidate.stat().st_size,
                    "sha256": file_digest(candidate),
                }
        except OSError as error:
            receipt["outer_file_observation"] = {"status": "unavailable", "reason": type(error).__name__}
    bundle = json.loads(zlib.decompress(base64.b85decode(encoded)))
    canonical = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    if digest(canonical) != expected_payload_sha256:
        raise ValueError("Embedded HAR payload identity mismatch")
    archive_path = work / relative_path(bundle["archive_name"])
    owned = work / ("har_payload_" + expected_payload_sha256[:16])
    source, output = owned / "source", owned / "results"
    source_manifest = {name: {key: item[key] for key in ["bytes", "sha256"]}
                       for name, item in bundle["files"].items()}
    receipt.update({"mode": bundle["mode"], "seed": bundle.get("seed"),
                    "science_budget_seconds": bundle["science_budget_seconds"],
                    "budget_enforcement_scope": bundle["budget_enforcement_scope"],
                    "source_files": source_manifest, "artifacts": bundle["artifacts"]})
    exit_code = 2
    try:
        tick = time.perf_counter()
        restore(bundle, source)
        receipt["phases_seconds"]["restore_and_hash_sources"] = time.perf_counter() - tick
        protocol_path = source / relative_path(bundle["protocol"])
        if json.loads(protocol_path.read_text())["status"] != "frozen":
            raise ValueError("The packaged protocol is not frozen")
        os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
        for variable in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"]:
            os.environ[variable] = "1"
        sys.path.insert(0, str(source))
        tick = time.perf_counter()
        filename = "qualification.py" if bundle["mode"] == "qualification" else "runner.py"
        entry = import_entry(source / filename, "hcsn_har_scientific_entry")
        receipt["phases_seconds"]["scientific_module_import"] = time.perf_counter() - tick
        package = None
        if bundle["mode"] == "seed":
            package = dataset_prepare(bundle, source, owned, receipt, started)
        preparation = {"elapsed_seconds": time.perf_counter() - started,
                       "package_sha256": receipt.get("package_sha256"),
                       "phases_seconds": dict(receipt["phases_seconds"]),
                       "wrapper_payload_sha256": expected_payload_sha256}
        save_json(owned / "preparation_receipt.json", preparation)
        receipt["preparation_elapsed_seconds"] = preparation["elapsed_seconds"]
        if preparation["elapsed_seconds"] >= bundle["science_budget_seconds"]:
            raise TimeoutError("The shared science budget was exhausted before the scientific entry")
        receipt["scientific_execution_started"] = True
        receipt["status"] = "running"
        save_json(receipt_path, receipt)
        tick = time.perf_counter()
        try:
            if bundle["mode"] == "qualification":
                result = entry.run(protocol_path, output)
                passed = result.get("passed") is True and result.get("complete") is True
            else:
                result = entry.run(argparse.Namespace(
                    protocol=protocol_path,
                    qualification=source / "prior_qualification/summary.json",
                    dataset=package, seed=bundle["seed"], output=output, provider="colab",
                    preparation_receipt=owned / "preparation_receipt.json",
                ))
                passed = result.get("status") == "complete" and result.get("frozen_identity_after") is True
            receipt["scientific_status"] = result.get("status", "passed" if passed else "failed")
            receipt["status"] = "complete" if passed else "scientific-incomplete-or-failed"
            exit_code = 0 if passed else 2
        finally:
            receipt["phases_seconds"]["scientific_entry"] = time.perf_counter() - tick
    except Exception as error:
        receipt["status"] = "failed"
        receipt["failure"] = {"type": type(error).__name__, "message": str(error),
                              "traceback": traceback.format_exc()}
    finally:
        receipt["source_identity_after"] = source.exists() and all(
            (source / relative_path(name)).is_file()
            and file_digest(source / relative_path(name)) == item["sha256"]
            for name, item in source_manifest.items()
        )
        tick = time.perf_counter()
        try:
            manifest = archive_outputs(archive_path, output, owned, source_manifest, receipt["status"])
            receipt["archive"] = {"file": archive_path.name, "bytes": archive_path.stat().st_size,
                                  "sha256": file_digest(archive_path), "files": manifest["files"]}
            receipt["archive_within_budget"] = archive_path.stat().st_size <= bundle["archive_budget_bytes"]
            if not receipt["archive_within_budget"]:
                receipt["status"], exit_code = "artifact-budget-exceeded", 2
        except Exception as error:
            receipt["archive_failure"] = {"type": type(error).__name__, "message": str(error)}
            receipt["status"], exit_code = "archive-failed", 2
        receipt["phases_seconds"]["archive_packaging"] = time.perf_counter() - tick
        receipt["wrapper_total_seconds"] = time.perf_counter() - started
        receipt["provider_total_scope"] = "Provider allocation, bind, execute, collect, and release elapsed is retained separately by the official lifecycle collector"
        if not receipt["source_identity_after"]:
            receipt["status"], exit_code = "source-identity-failed", 2
        receipt["exit_code"] = exit_code
        save_json(receipt_path, receipt)
        print(json.dumps({"wrapper_status": receipt["status"], "wrapper_total_seconds": receipt["wrapper_total_seconds"],
                          "archive": receipt.get("archive", {}).get("file"), "exit_code": exit_code}), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(run_payload('c-ri}33uE$k}mpJI6i0I%XFpE+!s}=&$wN#X}_t(*LK}mWL+MR1f^`}Hpxs|a*hA{iwG<PxTI3Hy64WEDR<iv2?7Bi5QqRGzWDtK+m$zqk3269)ivMe#oeAaPtLP2NW3(h>DOzv;!n<>+^}8Va9-uU>&Kq&yZJ|NzGu7n_2(y8c)zGwxrYiaspzL2+iv+T-|><!w)^>Cn#~%@9joOEsyXa8E4E*h@ZEm5KziKS6G<Rn*PC6*SA4zCn{u;7s@_6f&hD^Y^PN*d<=4D%w!6h<2Y>S|+d*BMwZpF2V%_YW{S9{-C<Whyse9J&a<i@+QT+_Q=j8`@#r96c%Ow>nHivb^kdp7A#?8k?g$=Q-6T7Y>zHgvg<z~6$CAQTWP0tO}D2bsH72C50UR0Y;>*a=3PtNzd1D`#q7fUSo`;-6m+w-4Z{rKv|^LMX){Uv|<>u+yfyv%=o{>!T$U%q`O#t%x#dQ(5dR@ZwN3>b#r->)6#{gVc|uww6@oWsvIWwV|`U+4dRV9Q0lC}}9pn#}>maQ@MI|74~<T0kXOBImcfJWwy#KCgG2f96<O&6W+9r5EdpZ#n!0ld$6-7yMJ+tl74?*}$aSFh7b#^GTXzg&!4R8I%E!+$c_iq^wxzW?m3`6-!uH#HkzbvW%n1O=^}Dei0=RE7K^hG<h^WSm!1F?l`}TfAH0o?QcYDt4+n1^X;AdO1!3_!uOFE#l~}!%rpqoIxD#6mvvqGS(f=;##}F{vxHSu&7wN?eeTw7R2Eqn#a_v3KM13Ug=xy%_fJH<UuH+BV{5j&1EwA&&`Z5^gup1v%97V*%-t|aSzRV9sIw9V(2e6d;8n$fAS_+i_x-vG{4fDJ{isSAizAnZClP3|$S9R*7KS5KR;3?>oVhNL>ZdHtc$I{8QD%YfxuwVBv`mvAj_Ncli>j>ZEb@6-_$;a_uPlm(Q<=kR+;3prp#Z_fF-)@`rODXHhGAIMVeQAPj^oM?QW#)2^spaM?1lj^GS0);OG4L+vzogVuVNMzH48ki<eFyu=j#0${sl=OT7V_#W>HdyNtOj}5+`NIiZJ7>glS?tC<4Z#s1Aa%EP#N@t+J?sDRvnvd6LBN`pK8slXuVG{?mPuzz?G6R8asD=)?a=fd7#I|5YUbZ1nrZis$8KwK_s(oJH;knWfKRT%sr~am}ZZ>lI;;R%z;bS?$5l)j{UDaR`qK-z%UKKqUu0Ew~$`{4_H6J5V?B;~bfWaWFz7uW_lsZ1WIAPzk(PMzDa2qDuYBt1>SHT7d(yI`DY{BMAfULVci5MS;ho(}r>ZYRdQs!nz!x4rE&FyFpbIpo63^e<=)42#chs!_rSUgTK=x3eqI5SX`uT4MQF$b>Olj1@=63qCuk@A3Wb5TP-O}UI8uELB#zs4TBJ5HA{jJ1PcR63o{w<6oxDU2^?k_V{VeAb?6pl#evGxm-FZG;Y-qVjJ^ccZso&7x~v3IS43_F63Al-bP0rBRx_5BsT&oZSNNIl$3e&|#_KpsywZzLqwlo6F$uG=)y$(b@L>r@Nfre`QIrL2XFx{<G{bt%;xcjLEJ$7MMIo%GB1j4lNQ`m#16=uEdOtr#^ZiQt7{`tc^|$H?Cy_0Uk7vRt;`yOm<fssgZbvY!V;sy&;N2vSiju*?j+3|y;yBAv7KCvEYb*)<EC6v?q?r%H&MOcAuvJ0tJh$@8hY{Qyiobwil{eevVt<S;Kst}|auwlT#6d6wMIDr|w%`E|JwJ#+YO)G9(;`TNph~^40Fe*fXJG}@gV1sxM6a^)R&2efd2@_p5aVGsLNm;L5y6I90m&h#A~DE@6l6ayVBL9T=5p9aVO^qr<uMpmSdc8tSQ^Bv48r;z-4y05N)p(nqZo7qSh+5A80Hf8Y1ooMbi)qq!4TDc4YCvDQIfzfRq0j%Y~+QDx~ZYk7}_Z5F@`q!p8mXQRYvE>*Kz28A-_5-S%W{2Rlb9<+AYdGnA|n!r)OZx!w#@?wwo=KBc()C^?v<+y;yBGyS=l*(QkiUA6DBt2kKmJ@#(vn^XBE-m+zbl$DKzr_{&T1`FkLvcKAoOJg_~V;2FV+@A<Boo{KTt!WZl9oHcB>V|PY@nN#iWw)_HK)?mT!<8UgzSk%sTzOEK4=kG2Y-@(I&IgIs|UwT*gD8xtW%^s^=H1%S=z=o%Dwp>nBtN0(N4GnkxH&Di3?sl8q1a)65?EK;scTi1B3k=x59~L_fT5?MSQoRO>oj*XIr_`u?a(O;;{43`VI12Z)xZO01{o*4x8)NGV8mxD$+;4Vw&L43|y*>#zrW}UpFRa`Y3$|`xBrmUK@PF|hC;N8hG>hvMn;8|(oDXcfWzJ&lYz^W*!{@ioGiO2{I8SN9=gq(G_LFzhX<Kg37E35fZ~3k+C!gV?wybZKT?6B>w)E|Ga`qW&#xMM-{h4ZTyD+}5kf<}CK6y$l8-uy|gdG-rc?zUI#okUl=Zp$}p2{zr?;KTuAP1S#rN6G)+F%d`BYx()O*5H<Gbc2A0`D)~D=0#g>PDd&`X9C4Deh76>htKB&YZJK4Tqd1tj(wfr|<(#)Q+vM`6M=(iN@z3j@)3aESf!AmmHdW2P5zSsx@c)7DfS|(Hgbu08Uob5GQw<!2eLdEY=5ZzrnfD%?|ca)oTvqW3Yvw39OS-`A{srJvS*<>|m0v2jb~d$D2pp8aAIUVOf87AsX+$4Co~`WWPgh5Fbv6nfnb7joGX}5%NEqpIh!ZqiKicZ7xzI2=XR05KnQXJZneeY;Y>O<8q8BRjruGGsl~1!bZQ*1e+fQ_#w@_Zr1LP5PWky@m^OG7<hZ(31O&S!vpzx$M=Wb+T3hJMNqr(Ojj_qH}P*h7totH88XHmPS#6r5C3tu`OMdjRLIWC<)MMS!J!(OMdNI0r(qvq{{|hiTF_Z|^F1(xLw2y*a0fSXw!4PSrs4X*4Qp<ei$ecSO4PdEZB`DdT=2?~Z(bkO0e*h@?$5ve@D`<>I0XYu4796jzC4JZ!2S?FfXTjYP%Gg(@qp}O+S!!KuwvzIlh@t^My5VA$OTd|fnKv&E!GSqn}bVHzMeOS)#MDg?z`?YUorrY%XjiKT87(swP4p97}K_unZs@ujdyY8i=X@psMFkV#Wqnb@N#0JtDKo+&793)f1x&$e7X2wmn6N0l$s;!>C+A0@e8xFf7Gi$va(zVE6&yvqEZc>WVDI4@^Bt!u$?R`(yV~I?P0G~Fj)$EhEqSs`;x}~cE01R%J=+sKbab8m@IM$>hzxN51?q11_p{0u`g)X$JH&t<eI59Aw6A36N9`8bV`<;i{&{)E3Gadc7DTetHm`ayc1cMG8U*X)MbB+1{-WF&#cbT8LqZ6pqHJRhN-d|I+ZGW5(cWUCIJ-$AQ!YmP!d$(OMQrYWsE<}SBJjINYAOlOJ#3eO~*;c$yTM6L3MTB-FL_4T@0(US~Rfzl{b2_|FS7?mHqyu?W5pa?4;yjqY+r+D+VKA4ctV2@eEBpQ9v4p(}7`><1>*Z`}|yPR@)_L=kK2=<DxApdXq2E-dgPMa#rtAtX=h2HhkKCrUzdS95!V!`aLyt*wU`Z=1u!Mjw|a5M-zv7djEuh=>&G;j&sry7V8rFk5|DoQ!Ch-oPs;`VY$3>)JQppHID!O##q;ShSe-z_J|^#S<Kx`kt{#L5{<E5FXhqiVtoxC$|@Q?@GzeZ-%qHAI3V~7mAJ<ugFSTf5kxg~8T-O^3t$@ukHVJ@KGc`hs&PqJ%Oa9q`@jvSfi{od!NOdDad6o^l53|AIUY-?8JY`0Kbd~fU0d??WT*k^s&~AH*o)5e9iR+d*Mkje6YfZt0^KdCl5}PQPh!L@?1>fSLDIsQ5K@{O%gVxDNUZ_1F#Ju-ko;M;1i!}czo~H|uvi=C0b=1T&=#&ZntWYL7%U;!ONDjx%Vy16x$>8p7zr3?E_Z0&=aLRTqNE|_g>uF!-|^<Kqz?X$#(=yeLxD)PDmI7zF4o3Uq$0We5{iDY<Poy0e5YAh4cGmP7M7`6iz~jr*?_Ld*4$o%NYo1SUz~Pp491$_<z`nw7bRJj_~lj4pcKXK6QjBmu}rJ7HaUE@+Y2GpVdo?Lm7S~>6$xnFd43C4Fi0ktco;!+9KpqlTW#B<H7KNT2;D&MA~Zs{nGmgp(mh{qKdbXUt-3AXW8hNUiY7w!f;G4Kly4X1hb6!G5$|`Ws5ncnpMefGFgD21OIC1VXjv2om0rQ%%#4Sk+~Bq&*U=1S7^vo*%H$&JRJW-?04&%t{{$Za<?_?P`sHZw%Bt8Hquy7v*HSOU$sNw}WKfy_d3eApWCuR-uTT^WYs~}aexen5_-7O#V=w0@>L!~0nH+U^3uf!>#GBsRkXer$BVkU86B`s`VrHgC>cVvm-yGJ9e?M>~_NMKwrR3oB#D&0?WLs6zL?m9freiv=VwH%5{TgNDP*a8&mA#tvn5$nkjuZ}mXSCSNDW)WV@F$c$pBLMSZew<&iBkt+%g~6B(ywu<4bgG~gCaMLk}bvP$W?|XukC{9bOlKTYQ&fILa3w0uAydWXfZ3XbD^qtE-s9khK}5j;V(fp;}&%#cFh7sIy|4mV7&^GFICl7VE1Z9ZlBITy<P(sUhi)%f*5sQT5yxNzlyX8>|B`5Uy%{rJx`*A5{K9!xnvsLn<u@~di}x8qLw2dKRr`F&1tR8oDZCDtHr9hc(*(7E^)|oR5La~7B30dYy1aK5M}*Sq81h|Rxci14lhR~TCchbv-WgT1BVcO{+?L-m=IgKyxhXt6N&w1xoEAv0b#(3W>VuR_CU3Y9<<7wKRO;i^ZcU~(aGKreV~3dIht-8yp(Kf8(&$^cd)C$Qd*R1c?s#VLf6r<LCb($qlrMfU+-|LFLboprjF`<S609|DP=Q9t5D~(|IQq9S24Vwx~Bn0&FwE8I;6_@5F*-XI0tSSKf;k$jh(?hcS@>-mE~c_N_wI>8;pvQ8|(%;hkcrL><Cu2$Cqr|@G6%Mvsk}of!@0-I+)|tHQKC3LG|eB-sbAX4pbsgr52U2M9@-fZa{M~nx0?7Ms`nGJvGgim#qO}*%|7rNUIb(zU9b98@m6pzPwaBfHp_uF=}3HHv0yKdJC%ec8SFe)n*4K9f@0z8P#SruXxQs*UjPiq+5Smk+fe`4;U(+s3)(l(OBUymd(WN*)`4LGryP^edv@>;^q@yT;C|;3AE$#!{pN35Wui7CB0pTWqJ@{icBOwH|;XMSR<3Yf3j<4tG_g?IQ!#n^%qv)DXpYoCN~GO3Y5nUUB*axX;eHl&L>G*+$`k9jh3xgjF{V>c1yP=xG?Hk)9skqa_OA|Ut4#tI0?Itbn68D1PufYdOm5%$4guH3dE)TXoYs9J9mA$)XtI!w^ULnF7QBm&DqWpZ3e-HNU0XJ)N5KF(KDE@LvseU(08q5fo5|xGP(VgkP$R|mqe)eadmaSM5uUE?!bu00D~;bw|rNkKdBlMtX=)AH>fZAtQjpmv}#A(T-6<gUJJt6)fqVAI=9cadUTJUX`R~#S_5AWAEtoN#)CdE1$M*dCDS1yFk}KueBj__FMMGKwuJ#P+a3#u1D*kCdwi-4?-Z0<tz7Qbe5!aJ9vzC=$Ymo(=s)Ev^UPxOKhmA$K?@zPT#XESqei%yIi_)XuJv-dE;6L{xw!=l)Jm6B`A3kyq>i2A^3T=pdEQ%fSOis!37R8Pp3KBr(`#dpYmAjon|%8#tp&cz6$eR`qodEX3K6Zx_Ec+Nq%a;wIv)xfr+ZNds}?0a9#7&t(ddBigY8tD<JODY-Vx^ajv*&z!fsnT8~Akv+f;Q%w*4MjIqWzpm`e-*IujR;<&rH{@1ICs5cf;-)rV@an}~Y_q1DeEehVX*Z$8LF5P35Pn;IyLpV8GAMx=o?GZA&rnM=FNk^w2tT(n`BYYnNn5Sz)7MIi@<=W;u{(A%1NQ<3loPPk}y0!gPyl+r}>wZbP*kh!>5po@qK7_X7%cVxT5C|vmJC}_>r>Ky1hsO|mx_6$ni?ujqOr5>0WIfaJhIa-eIpX9)=3t(S;#YR`UJ34_8*SquQyXyl+Z@s2B%Hj~^=B%n<Fhv2_?$6HJGy0iBr>w8(+)CZVnKs#2705(qVuU)iFye67FvX6DZy!?eV4Xu1sITa7T2w~=V0Fzz4=-I_U+7y>{ncCz0-DL2<wri5&e}TXv@Hl)%*XOFRb5nqoG|DA_W|)DD7fssAzi#9Ms!*0`PG+}qoy5Cg>UtFMo)#K4wj|^B6(Hz<6*=)Mf#=xCaC_Lq2Oq8VTGQXo}J=ci0ZV0TDZqU*Nwc|^UA8oqO7cWQE=DuQ<h~#z`V+<vnXVKkocv~q9}|5x2Sj$`*l#pWA64|;Krr{E8Q!ICjU@})>q;j5#Lb&Vf$jmZWpV=ihN7wru#mqb?U{L{bmgtk>%VUxK&k09GyZluPB4cbz$m!*NqD|3kyHxZorc=2!pszV;_1|MM)idJmG1|DvMAsvV^Me{>cmL1s(Vp0X^hFl!b{QB%|0<zg*ewx8}UzW^v-gWm)Zqb&!GWRFt*rWm)Qi?i|4{1q*mwMnzRcaZmwcW?9JU!mF|(OA<d!sti5a2Yq<sFzYz`|0m5{5cmbGEarJWOM^OKG4NfLa`?#&gCK~|XS)pjC@G4{Cq9kS!gC8R$=tFEzkcSDAo5R~xn^+<67E3@E^tF$dqG$McLC?sNy&=TO@MMgsN%9t%OtGbBCFgWu0rm6Wma%Ms(DmKS(+9j^A<!2%x(O5^A^m*IQ2Zw4N~7tT{j(>MJN||39PCx%utZ{$&pEAz@mQYMGUO20D1|_&h>c7L2L#^5|(b61RnGKqD-P7NJEcDX~|jT6+uw&m_6EZ^o)2L$I0%W;0LVCAdEup6;T?caSZ~+^EmgbFbfh`sbQIwnVTeD#p1H^-7L<ss%9}PSf0V7n2m^37>*=$y+@qkXr6?z8+#Zk=DFd>{6=7rhk*|wB!$K1XTdRP>p>aVO8mr)>cEeAR)=0(@v8RfsLVJ>q^bn@R7F1Qh8Up+;x~iEifo@I)uXN1lc!gzw+~pqZt27Rm=%%FQ!hwjR>BsVaRw_mWl<TISy;yr^cL1KJc1<+0yPL+xAwxI@YzVX2dv+*sa>QGo?1T~le+#<p$m(S0dw*)@#2I9jHPu5>okqiEUAGvlcKI*)Ay>NW+{WGVI8?;7DcgN1QiRuZGGN9O%GUwal&~V`aBB?H(@o8W0yxPNYbb(ys)le#YN1mL0c>1n7bfi0~Thn=az92fp#zwcblf(BhFLcj?L5Y%`uKa+%i9O13xW5w}HWPK}?1TOpWJ3rwX@-G4MBrrJJzW^W8X%0uMBwD$1hd+ZNjBJl*A+-Qs!y67xYTD)o5b*Ku4HxJnXUC!y<mRT)OmyQ*Zq7nD8>ybsglh6zSvx}a7^rCY<M@Bd9!RQz=lmBLa<GuY44IIClrq@)1FtoF+Q_6E-dHjF%8`3&p`A2=`xQw)nss*3vPSAV4iWlq!s))YwU7#Is!DE3{Jfeu#Huy86DOazQD=LIM&nV(e|=mLHg`2i?!1#n-LxuB<df0H%!l`{o2qi;EEV6Mx;qySr>;we0;qJT4ydtqIAE?9Df%YXx8KdtKmc7ob1%Q#5fzuJ;|z)Ff?4S}u%9e}kC|D+%S7%!M#GFD|(6oTw_0}tf@D3f48l#yGM9tGJ&QAd3LwN_FzHb3ss`2q4_Q{r{$!p_TU3>;6~It}1gFw_FrXbYb+kmv#ITTzvO#0WwBSD-`2Rp8ZswUzXs1ym*pW4r|NL43Pj6#6WPBUC9uA2cVQ!@leBw2C-`eHH9fm_kq^GB-`aDvAFl3+O8+sL0|d1v+c6*I=T`pe|VoBEc&v4!>p4rPzzX951UV3R4%1@*?x=n!!}@B+MRn0pUMiB;JO`0I^R?pkvJqukyosacdsYg8`YqZW(#W9J>@~AdB};uD6FA4;S%Zys~jb^g*}`c%29HNK^j)$@Xr4BM1NkVea{JFE-waGvWMkqmtX&g|FXON5d?f2NBv9iT*?#TjNER@O0|;_A^Gb5Ut)^f^w)4-?H)pyXMw-YjzEx2hg9aJ^xrNCA-Qn?p*uEee~o>wC;;35<r+0u=9ZJm=;kTx(Qg&aaOohk_1TrmPL_7U_`PII1faI2Mh^|iUpPLF&M`V%{#u`ZA#uW<nC-xj%TYM(eGTiv*^9Ev*<lR)jvP~>7QQx@{bnR`qr!bx7TmqJ%9D)tyLzl%lz=`KmRgNDio#OzIykr+ejo|y?g%458Zci#D04Iuk@xX#bk7Hu9w}VA!at!UCzofzqO^0dVDwh_;dg9_1$hWR0}=78+mTmv)}B2EBe&5&+kT_YZub1-np9?n_nf*;en6C*D%AJ<Gqh6g_j1fDDWmo0I~7q-S^I#e<U}xJ>LNXq5BnUs0PG!ahg5fHU{_71v4%yzAiVF<TIF-#eTo!XM9~P*xGsZ^5si$6&?695gB@Y*c=+?g(K%j*QZ=kv64IVE0h5r(jNlvjGD%wTX1yF{oZL6KiM7q2^EE2dh@v{nM45O;<LD)tQY&f9Kh3aRxG)W&yakGl3F^H&&cnuzbk(4{M)P7j=GZC>>PP%2sE=h2TzI0y(5K*BL#?VcenY}ojMvH^oeTt?jx@#T(7w~)b$c6*=@Gyzg`{0)h30aVI06}d)P}K<?g|csGsh493_-6K4GyUzsB1=PPcT&gSlde$+vNq)_lsT{N5q25=S8cVCb6zgTC*#n&Z2{#n^Egws{?qgv14#^;|aC=YJ!FAg>n9U+@C9qZ&wWY@kMsX}^GqG;9=mT((UZen`S$l5V+iU<B`5HJOFY=!SD=eON9{S>5xJfQ{n}JtfrmoZ+>K1qnu6Zi)43vyj`DJNH8{l%Ktb!nff+8S}9~)Sg^=TzABMd)eWFDjj&{0a}Zr@!N}6&Yz#ZaeffjJoC?sZC9UZK{DJh;$aZsfr{^iMUZ-7RKw23TsHv)0FO??+Vu+G4Pa%2ZsbLN#mb}tlM-yNzFY@B=j(>|v{M0u2{H>NO|O=GvDP%_Ky&`)<?|nYemURY?k$qpe!p83TA_OX<PE>$&DpQJ{o?b?dA`0rEcR^X{Nv4HGjo1j^ZiCF|JS(woe8MD!F2BY`LKeu@my}L&KpomuGe&l?)-*3u=92WTFVxcCf>{)9LAp+kiF*4Pn_-OO8pHdY=_P6Zf+4Mdz~M4OUWYp{kA!O_N?52EQg*8xUFWs*<C-Ag_~!^-Lr7+KC{(OwcN_X4zJkrt<-8jEtPdSFGOX|^LAJqsK|MRd%~JYw}8ou7tWvl6<<vI)1;eGSeiE3a=zw^vOz|lg9LkqVIPa~+4fLC2cG$%`|Jh>^zZ#YDQyLQ+_i%Wza4N`;ors>Sd$$MI@)d?qd{F^er@Y!%ZL353(a%gC{29RI^nAVwv3KJ@Vn`pU{(+q$K0(;iExL=j~3gNfmGsr?z*r#BZE=yTlDBw(3l}CUuGu|+Z8KE2p%bF5M4$oPrdR1L=$TmBx?(642jMKTf`0A)MHTzmIau3JS@^6ab1?Bo(tlvih?Su(vahgL&Dw6<z8JCCA<y1{<5H*1+|L~LzEy0cz)B@MabCOvum|w*oH6gbx$Jvjh2=po6J?T76Lq(#x&{y2(X8-3e^Dl=!yXwF&c4y>n?O><<OA-j$U`h#B^BbnYn?Sn~XlbCOc49jPod{!zlHmIta5Em<#?CV8mrv0^4Hh$AoqX8(@YIeu1C4U@-FvSTA5{%fMe|<79U1yW{j4ID$PS!I;PB?~%BmO#o$H?fNO+`M}Rn#tJu%y)aCw(u*VC&4RS3>LAH@<rQ^WarZQ8l|6EtOfO2(Xp~Y|i(#5(X&Mz?nZ~J$M^cf?T^_p#aEd5-aaq-1Li4QlYxHc1SWw1bSQoImA4VxC7WL*hxqj+qqtqg}SyFj5=tmWLH>4q=-?@Iq>x6j`bCc39f&}kbUFP|q5`j3Wqb%`?0Iy+BqZSq2XRkot+oO*ER%qhSTI-h%V(;N)H}ryNoIy%A;YG@MS|%}Pby;O$5&C$^o&wW=Fm&rMi{c`QGdx>%s|e~VLFWt7BnfNwC>^<bgpRnpf~`0yLa&a~#4Ws-#lSMWMrgMx^oufzLSP$M+kpptfiBgdA68Wmq;BmNkJ6FPkI)h37kI*#cmX;b6jgypxPDOwuE%&9g{6m1Trr5BtSl2K>z962d4b0fTd(?d))HqTkI<942x~v7y@12^nz~U0LtmrcS>(f%q(#9~UX%#0T4!Mr!QVbYz!pIj)G@4}$LYyqFjobV2*w;lX#wmNMn&Y+Ab;wzhE*Lf=JAXL=uhXR=vCn(?mo!TB80V5f(r6DJ$Vf7%0L{YCG21!40TnPu@{%T28%6AlaTwIMOnr;h&A6UD=$VA>C$HbY<O;2vxt97PmGhYN9YM>iB|?eR;K9T=oO_`m2sWmGKoUQi-gA>j|0yaaErWPoTY(Z*A;Zm4XVfK$zyO=;K!K{GXebK!bZ$p-z{nvw&%c$iz+VA(=4cx1UByg=M1dx&;@%t$lM~X<K%IA@)+C|!%kP#UIl{JuL~Z8csK4Q=w8M_MlrvRQU=`Qqxb@$Rs=CiOE)O9f@RzdAJCJ3Ie}cz#G(|I?f7cQ+yM0+R#lN(c?p7crJxR_ER3VHO45);3D6(MyeMExuXvH+H6D+AboNUhK(Fc7bDZiV3&z#YI4DvC7Og`DdqLopF0e=nTU>xDNLs@B&OkIFk~(NiaaH-AA4RY-g2;<tvwr}^r?7UEX5+MiMjVz!6qGQU1rSqu1>XHuA%hW5`~pTjWhr_pWuVxBRu`aCof|VZjX~C)x+UYi&~YsZOWdcMx``LN<D8wss1|j^gV;qy71iks6plKCm09_9;w9)CQpPFtwv0;`x>$f&ka-nI+mQK>)0ewP=}VX-5sT88MPRv<ph3GaSSPSW1NoqOM6i#s1m!8%4Ixj^@3@L%7j$PY39>MJoW6X1l)hwM6eS+m4PFh3MgV(2<yV1=Mp_tUE+`cR>=UfcIBa^rSXErr(AOfVd|rn2Bk-6~mmXtcd{BH+HwGgI#DB#>(XN5fN|2~-2(}Igd@$7#&S9&FDnEm1gQ-MkGW6W!@gsHSk+{qcy$q2MLA~%`D+2+59^vR5?!~Z{K(f{ekGv`d^CEUVzXGPrO3>WhI`U)pkvj7@Yz8K18T(lce3f}=0TdP)2rZw-X`RMy36?Dwud$!-GUYW`R8a|5cM3{i76)L|ep6>Gz3DM##$!p%F*`^R`CvrErC)-6QPr@wff^Wr7S7POgL$DJCm`QoT9VXvYgU2r`i*R6sZNhEGhiYGEOkrx6N0LQ%RXThOcpw`q(xYO=!&=(!LA;~An;g`F;G0<chI(?>XAD0IBXVy&QwHMP^V}|6h(@Dhox77)|F&+2^<AFENt@?i0mi}K`AL%3W|D){#Bq?J)|@Latg&Tc5duPM>MF?^FuuBEz=6)aFQhByaZa(Fe=Lc1T(M|?170Fg}`^90C;}jS0OrOmtc=SgksC*_8!d-=H4GyqGIlGR8X@5)+b0J*hFgdMFo2zOv@B>>&Qj#{y5-%;H61|&hlWRRt4-g0ecA1r*V0h9653f!Qu~qVZl5DA;}Y$!Pq9L2LzR%{lV;m>g)jrBrwvk&pB*@pgxtbf5gBf<`@sSA`$Gr9kn&!-$!@xGPu9>)NC*Nt$vZ)NtoGOL&yGM;#m*L!vxGR>tQH9w@Z>M378eu!&p2_hNeT^#am$(?G3X6m+F%4%5SW8JR&~m(CG!@X<|Q3>1iDHdmp$q`93uUBFlbC{SQ*FKPZ7`x0Q*5%5<pzo%?Fjd(f!EY}!2T^js@;!TcpKe=&m^tl@!Pj5#O{xhFoHzdYX`U@*^3f<A|3Y1|)7&+j~qMA%Xi_Ib<;-J?uq1$*4jWHgsyhi}AF&!))}^X}W7@*?pxwV%d<^Ex#o;%TRBCZ5_H?TeM`+GTyo{We4Tg8P#WOGlyx`{>*klx3Z=g0iGDjbi<zow9=7Fziom5O!pWSXF7zpWN;O6lD4Kt%RVeGX|+xY2L$Dnn{>Rj@h8udy^x~_C2#A>r&M-tFm~<5*3~~AJ#<r=7?BqW(|wA)+~u<F`;j^0~2w?1-89+G$A5;c~rhNO^X@W+)vG8Mm1ADo*pLqYw-;MrD}I8wbd(JH`+r918Z~GJN06Z9(4{|-#OY9=_?@F7n=?`yZmL-90O{XzigLmkL~IQ&0V8^M!zim%VD=f94&dDs~>+}Y{?5&|4yWh!N9*?|N7&PuU@=*{!{+?`9HoSIQVsY%Y2HzhEh}Di?8zBc)y++RQ&elr&EdOUrm1-De96M$a(SS=fC{&@+XAHztmpGruS;sZFSgRwd<|gb5kAhPwjfA_S{mt{;2RBtku_VUjF#%U!02pr55}3^YeenpTBwW=U4yxW&WpsefJW32b-z$6n0-fl>fB2^b(*Ar&?h%NwA9!gd3HxLDE$n$cY5rLpX0bDFBu0W3VgyEX1TET)54auMyv>c>jbDScU7|xebY1-W=AHcZG0+mTXm2>|7QlWVwmaz3I%sv!f@y<Saze{IIPMnTo2k0X}4b!CtccX0<4DT<j7-mN1}I8+(pRPhb&Kx3Gf*5F*g;2pJ1;MG*f2?NkjeqQ4x$E1_mgxRM5zc>aOkNm#}nTFIuFBODLH*6F%uM3m7T<vKPY?-)dZ*%Ce_O{D4+y*myXV_|*J@<p&p{EjeLdLH`Zxn+8aXs;asXw~yvF@?sg>&>Gi29aaIaT8Wf=dHmG=5#4)C#wATT$y=p-1ZSMvn{IU@GEh)O+N~EOhpm9#Opf_U0*j{Y*#%didTQ{!{_uogj8K~@n|;miRIR$KY-r{ODo?fUGN4L8s9Y%I`HK?d_5ifwCA8SQpZnF?(An>u3K3b8j=ROT`*E~+$zzrNBpDx0AS{)8<0^_h@4-v#PlS``7lnAnDg&02n)~@9Nqtb^F-M{Iz35zegp%l50$H()YY=$w<S6%Riy2x<tq}j_n<u6)L=LuLa_Ac9+nfbxoJm=w?f`703EhO2f6ObuP_&d`R+Ife(RNgpu{?|+tr3Qw3;a;1<3!#k=ZKV{`ol_!`L!hem83u(M;0Q3O}i9wm3s--eu?$^cNTE9RE@qmIRu*=-~|IARSK!+3L$ni&Ej(Dzlep8QqRs+qjT}(2|LKq=#G7BM++RYjfX~>f`+17TX^Yb5Ttxt|9u;f@wsbc5+EYMTul1?#K%2Q3!PWO(3z6@P*&zd|frz8ceN__tPs2OW&;c?@$FBb}79#dr1u+u2sjKHEkZ6d#HM_@Qud4SgS=0)MEV+#&1L0!KK~a@2%4-W`LOEz$tJ@eMYF?<cJ^Im59S$xb%&BA-*%6aG_h2m}36o&5Lt4z5SxG+)TYlC8ZFvfR1xrFk^erMLCcOSaf2H%B6cXZF_Kn_!?Njudupdc}11>WtAX+h6F}l5Jxh(Lz!Hi5{gndlNt$W1h|#)fNZ{80Nt9;2f2T-ng0nXc=hYVpl3R)jLJ+OQuA!tp0MFXzKs3A+Y_=w{2=3uxC*gS1F4;7NquWkl56>9vg1pNE$B8vOZ38#7Q=UrD%XL122MbrUO}^B4g9u`tWBPo58;xLzP^=-hKT-?I7MYW<fMC<ivIwmHlv7?7(%_&tB*EvQQvfCo#{(EMZNse&9_0jjC^ZO2ogi%EobHZ6VspBpwPrD9EzP$z=Z-UTU6W05Tb<dWgC?!<8DlRu-1=u)(=Y+FS^pTrESs@rvY)NHfge>;*GIK*$vUacQ}slk>|8ZCsSPDl#xY0@UHrjPQoP*4c=hStgKR^W&{UrOxgIw9#wHtB!*R<gU|GhOLwGnoaco~ECS6=`rL0w7dc)i*{P{7&;BKsKS`RW{T#b?jZ+2dFEN}tjNdt&|0de*#%Pl;0Ug3RE3nN;^z{^|v)gZ=Lk2T8{e4}coGQ}#gbZuc26??3=ig;(Uu=r|6%EbvJu}-LgotoZ;8JydWf$x$9T_63ayqx+!6Lb)1}|3wC2}lcibZ3X2k61e72L9IhMS}G?(G^{M7619@bei4K2r)9No4Om;&M6JiMd4#B~Ug<(Yk7qL>piVfTrAxC0$W$+ofdMPYToNd7B)jBaKd^{;fQ%-l!;SwgiGvt9NP!8*YC$l*qf|Cj@mHAT0Tjwm0!;HdtP79mWTPe4`3ZhwHgBE9eTPGsheIN*5jfeE8FjsIcIvj~^*ms^TU6cGcgq>>EYmiJ=1BIOJ{$p=PQPtB-y^csFTLz28l68`Y_a2rnMllRnMYn>A*1o3wIRC%PF+dqg{+<if>zi1z+>Uj}>efcxTZpQzASXL`Hag~%9ltVdJ;`_oyL_xI(CKA&756gY?@5!+4%#U-iv1FUn|VS=ma393b#AW^sG{6B4T@O}IIKicO~;D}5*-pmQS={>0w-<cO>k|uGwf~vQcpDMZ^tH;E~f!j~QG=!@RTZsw;)(5^~kUsLAJmQ<_@ZDDBZcjZ%al%bs7;D_Wz(!Rs56z8@TP-jkE*wK$97T(<zRBg8FP-Dl6YD5nJQ+VB7N8X;TArOIacB^uK_grsM7RFt)$9C+mp}gW{N2kR+7e6tkuNXe;nPoLDa-^_1ogkc^R0>8JMi=Xv+<k{rU)~$w$TSNY1=6q8i?dyHtRF-wK8b&4hf0)9f|rfyrGRLDuMv}gW`bMIN%FIdFv*&7dZA4QB)4ZVDi82cSwo&3T<M#gy~i;EoWm^Un$dBFvogJ_jtHL=XjQQG4Zn01-*v;=ZgPL2WoB4g-``E+c3Cb;4?6G5JX^^Bj^I&QEXz@b^h=N$BR2R493B**h}gSrpdc&S&N!Jk^KfHQp?5G`d$yF)e!hxv?<buLiZx0TqBc-7xXLWtGmHnr-K1z9?yx-*Yx|~x5EHz@+3ffz269<mzuetHm1XyxQ%osD}jf@r47I|kxxc62ahqclnu3J6=1iM5dvD&ws$6Ko3*VOhyOh(Bp>wiU|Wt-4+T}x-wpbf*hRYNE5<B$F()k7hS?Z8hII?qt@8-7OBYt4J*w{!)`z4p8Bp9TV&CyJVz1A8AG8S?T+;^BcTTXs^e7uZrMVYz#_1fDnFpgMkk?~>^ZP!9U5o(x{H|Ag2&QI`M;;f3W%#1=k-%eYY4i<%J61*icSG;=_3kg07#M@t>l<W$1xzo4ng0{8y?U+pFun$`y?UTtCYsk(ujU?#pE^+LmHb;H-<f^{e_g~nW33!PZS1`3eR~Ac%uox4pz(gR;Am9Qabz=01bnpk5Ng_h7BCFdHdt^B_HD56<02LsqToLTG_Ws{MvPFaOq*)QQiN^MW+I+yL{rnew6<XNqN6_yZ^Y*IYx?F1rOxip5Z0}!;&pIl+v?Dtb&}`wAn)m+CV;JScAbkyD$(17lv@pf+sOgftxkc*;=l8M`{~u6@;ATz^6u5oFZ2KX^3B^<zy8u^+YuC7`FwT^(${eQ=+)c9^c72Z6a=@s!qxbzt82rp&^W6YO!I^iT|GGM6voi6ZKhMzTpCZWjvT)9bV#EDrLE)HSEt;uDs3fCWPhxbzG=Ul4j%Hzt5`)z>)wNj*z_^Qy=mBVioMPHA_t?P1b#lA{fu01&d}}W>r=Cdx&FpV)Pda@*#Kv1ojxS@THh7w)ckg0l<k0kZ$+Ut0|L~(LxQ%O=FE44bRf&ws7<P}F^bAepijMF?hXo8`Yk!~D=mkXwLTet^+N-SODQ(j@11t*bq=Up;5qeK0rXc6X}q-0ES$f0A{@o=`!>NN6$e4$Z1y+6pTo_8KCQJa+^~T=R;1G$)~LN*^J+fO6Rf&bV{*y|nTzCwjg5h42(95j8Ff>mVoy}qiHbN;@g+J4MhC#?;1?b1qT^h2jEjzM(cvsQltqWJ=nxhWv2rEp9#@eh<+@c}qw0g7nH7;9G+c$EPIXDqujB7@?46Fg(=m5C-cH2Ysn(z&;O$OCr<{UL)SXc41(HV=`$I6J@>T$NvFxUHNYj)vpLv+YCSyrjMwwUnb;<m~&3I9yQIh#Vk;Itl!Oh&-D`5dvS>;uXMK-!VGIdT&Ex2kdbj}q)er_kmjbQLPv8BEMQ*rwdW1brh1Xm*H*+4v?7lz&N*#UUq@qzV%%zfCvdPP;ILCn*T#RadkGGlJSlFD=asE+YrQMxJoDUvGoy`uD43S$<;%=KI^tG<3<{ceP-h^6)i;w(GSy@AN_6!nMI??l2z;$d(sCV8<&r&m&K#gJG@&z{*i?yPU<U>CI`ZL+p<MlW+~agG7a55mk3g3O;3veSQhH~4fsc&GpLZt$tRZBqTSY(h&Ykb<etZGIFU&jnajH!HUL;Oq{lXnilj9Ja8jq4(Uz+24SPtQ9&VV*-gdkUXL~y$NmB%R5Z$;E2tmO<Qb&?Xp|mba2IS-_n)n^)#~!VAzo`?&&<D=_86GE9e7?4!SpJvFnQMs=VSK7sgO*H`~Kf?6|6kql-9`s@l{S#%Uc^ROMi7Zis(8ex}6}ykZ|YTH<IYP@q|}UzF%K2g<-Y$K&vt$z<0^+d#^S{IL^EbRsNyR7F)1);tais5>a5!b5z^(DQ>hjAIbqrB@X}8X&-6SX7Dcc@YaMP_F`)xu{Ul{%^-qMqU*6!zq748FYp`Ar4FM#&*|;t4oGK6Z_qQn1r;PYPYCSAzAZJpq-Gt4;m)wj_+=G!$mS*7*D62F;IAR+^Io%5x;F}sQ1&&W(hpP*JzsyUYa{l#T^!YzgCyitIbDXwlne!r9cIcm6#hECVvfz*4-ISAa~Y$|7o-PfOK?YI#(2e*~VFJz)F$9n)I^@)m*R5r}OoC&h|J?$X~L^+aF&42^avhz?sujTb6&|J7i+`^3T7%dG&9<{(_fp^XUEh&C9nh-{n6)fAf#8#4|5>zy9ghe}4G}BOu+m8_n>c_?!L$mHM~Wuf==JK?ToJ{40PmJ|0A`@fI%s`PUyr?BYbIy28Y}=F5ZlX}PG$5_tXm&GVmMzI*v5fAK4r%x{GstoQ<VTi;8<_Dk~#)u11Yoi*sQFCm~kH}OLMiy3RNSS|1%yupwNFevtD(4DI#h=1M)L+-K!sWEe2c+PIod}u?`L_`g`U+h-mU=Jqx3NMn$Ul^wy<6v&*${QDhis(!gWENh9q4o??^LnwyP>@<=CPz!F-of(TATxacA<C|Z@0@0FOKnLXk#h5q(zmO^&L3$S>9px)vs-)ywxG$LJFnJsQpla^u#*gbz?I<08#!Td;iVh!JRVbn2C><p;{|+2s|x6BK9FT0%m=G3Ts*iOU~#UtsQMdYs69y9K^7OOmuKD;dWwX{Jwuji%$(H$enQcJcF64v9mZB{V6?QId8CZ6JQY2MbpgwJa^}eoKf~)=bTy{Wou{-y=gq(G_7k~^)ZIAHf({vCK{mh^Fr{<8tINq}_`dzjS09LtReu7kG&zGQf;K)w$pc!v)2aQbYJa<!s_4fh)*w3a)Vb9k%Hs!MQd*<VnN{giLG5=A*7zCzFK7`Teb6K^;kFYiH%nuj<Z&kMYNh>xo~Y0)$rn(gk~wF_3|!9V^BJ8NUjYpt<dJ}2&x`isKdLy!hSfYb>J(Id0^5`emqw&WzMjdqc;k~V7a#aUy_xE`G2EO>Z0gpe<U7X_h?=kl2Akrp^oNQq?0#5OiiuNA3STi=xWlX>+Zg1R9l2=8Zzr0Fr+xkrwY2j+Bo~KiKgMgl|GHh>Za%?o5KXP#j!cs=66jwtZw{+=(P2+VzH0|z;4>kk<*<^=@I=UKA*`j0#ww;Whd#qU;(q4cZUM{=O2F>z7P&>PfWv-sy<^q<N2w6lyTYGQvjg$?3IE;Sfck+#Q^Xf?s28uCJ}s*K4QMPJ^fT22sIVZ@u7MB()&Z;i2Z1F3Yw2cFNjAmsb<xD6+=C$dxLM-qX-+pvxo*|;d4h6tp*U`KV7!$d=<Bf$&G--+!LgFGt)P48SOFmxruXzl6GYvS5sEm<3k+sCH=|JM8VrKj6eFNzmoQuc)v%^Vb*Cb|FlZ|x5h$vgv!cP1eV`q+aDxYa1Qqaw)+#5URsFoF4oe-hgv94L?vr^w0du5=Ed+K8ljP<A2E$}J*Ttq*Tox9m{So#pLq)nj^6Ieuu-<&a+gY|ZG+)a>4Jn#a3m4Q-=goGv`HMJxLkG6?{HMj5v)x1>FJv<(O}lkjrl0(X-SOQo@O+Yj#>cnK1(+*Q_d^V8*-#{E+YXkGHER%8%gb0fl+r4<_*ghcU^JE8gNbs-$MFD$n0QlrppCJ(aI`LI5A$+!y`Yn4*~}cd7}ODvC^J0wbHZu&gHJQ(W^s*yuj1o5SQe5YC!{e0U-jRRuH31s-7=}NPq6JwsOmHPZK}B!h4f}oO+>BT2nY5F)t5o_bu<)cf?qwwZ%rB}p7QzAdd<`r-L^Kq><_P0%txElR*JH#V86p}CUWFwctEh*+%90p!Dx;(h)avL`LYK<AVm=H4a)1b6;x5>jxTGU&c<K$gSc{Bn?mtPhx|xoyQEKNFplc??-U#LKOqX?gU%i^$5W9zB}*~pfJ~?H2HTQUBj{SN$=yt*BQ4^X$REBFKa5V0EcVPvdt$XO3EIdCYc<O~YIHH1^+^Fih3BmtkRMq>`7MG~fTHuRHR4W?%%{raW0DbMVixzx$}1C5^0iuTQeWV!?f#CI5`_iDrc{FB*uES~L8h(_Mr>bQfUWI!8<eLOqCH~}UW(@=kUN238EEVQ+L5cg=Dd<KbK#>1M)x8__rT1zLf57_z0h`f$A1|S4f1-iYxWW*0LhmR<hAk=NyzE>LpB7YGJY5f(J_y4m@#P&Ip#k<fA{C^dKF_=sr^F^<z!?tL6{nAQl`h5SJpmXaV9sQ_ICFJ7k63{6q3*vm<C&QL|wz7A`R(_5-{S=FW&xw4vAn!3pWx_U>$itpf+OQW~y-BF{@4GqI;xr+_F~M#eiZV;7o|Qf%mG-Y7VpXA>Xa9C&JWgE-tSu*cvLkV(SA&Rsfk3>U>*(It^3O(Y8pF(%rE2Ba;7vlAvR1pgo}X!1?;Hf*BCeE&3@|Esq=ZW~pr?jg9hm7ri08M8d9)52WZ@+m@(I-h*~wK&Y^NmYN2X`-yvgS=XhXWts0$9{L(ViL07Lb?p1xMST7u3!~U88RmD1A{M5pI7<a}0JMIv{a~Y(4usEOTvmui)48I?ltZUnQRDTrRpFVqsx@z^w+wGVD7ca?eFFU)F(s_CbJOX=dMw?LjFWsTM_R+X=j*w2X3Wd&!A?SHcyM!!j1aCcRt`~Ke(2w0Q4~c#1Wfz5=U_c-mItsxInFtuRnEiEO*7xk(g@*>V}52KDVkpk)4cr_w)`**LO;s9I1GX~3Hg~Dbv_<Rajx97%<&y_3i}HyHw9=P59$~Y7e}cVdTtPht{1rh^ejBFXa3yH5LiFRk|YY#ATh2r9<gH}k-BKG_k2DC!8ue|y+4Ts1OGpj1>?CF#c7<vEG0=8cqt5aa^ggRCg6rKux|{)$4z`MisJu!7|_dt3>HY>#jfvX!NBS`+OH(?G3P`A>&y4N|K9v}sMvp51_a@mq!A`X1fdbxE(8C`9O%ah2tn9mJy<0q#{P!`RRlGuZr>mQNz=u<Z??~EEw?u$Qn|V(F|N?5wC2)F4y%LtI#3&F$L_IW5wCjlBK14r3^Q^A`3RFc-nju|?Y~dw=vMc?Y2U27=)YMX@xuF2`Z$y_`B6m2!#A)0ksbddJN`#@{CAWcru*S`x7lyX&C>E>i^4Fh>ag}>R>yJW2Wgn3Zs>)axe;bk=0(PN7{lziUYyn3t#}o)sHj=sc_nWh(q#;XjL)zdakD6?!z9ZBH;I!nWJQ>9R{Flrcu)k4M^POFWmy0jm0M*|6?4~RtmH`&!)x7$aBjD<0e<5#kFJ^y+f+=F%$hj&!nyZddGLa^9Ew-Fm>0}Duf=hmc>9hwOXj=_bqT&?Tl4`oB9M}K9H&W;#$n{bf6{ecR#vhtD;7%`1=sO+kIV@c2cJ4<E@$;#xM>N7=sFvw2@7k6i5%j(^t?1E3a_eI5miy?C#hfYG)NL&a#pj#FCw>!gSskH#<DE(V{t$xS?Z(LJrGO6EIjo<Y^hxl&$QF46}DmQV4{;_Y$wP3`P+ZW-~RgBn-?$hpP&Eo>c^LF->H}?@tJi5m#ZioX%Nyva$fxQ!*l1y*MaY#cY!#)Z4Z)_o2AAj9;(>#@l|6b8nFrJj-%<&I@H1c_1p8GUj6v$#q)Qse*NWGPley>isyp8P3Fzny6P}j*X<R9bL>8}F=aYx?b#^OPD{a~y3MxLVt9{DOFxXrbj&^;{bDAGX|u1i7HVs7wmX554#qgnGg84AxnGRTFGk)MBkPNi=EX?zVx)L661=F4E>{B)5TpGwXff(<`zm5(%u0{M%b3}#+OD^KG(tFxtW`$NDkEc+5$vF{Rkbt-Uv?u}LK9#`%2?4Im};z7j~Us|4*Q$U?yLnJ;8lwrD1F>#jsOPy#VPK{za9R`O#Z{$(2t9DCs2{&j)W{jiAInFdyYYbJK??x^-90y1y^uiIKCVF-Kc&nTtNExcbxk*_8T^8d*^pO`W?qgDK?}`pkqCqyI6L_h-<wP(bAz_<M_w`@i?@|5qr3Z5$P5Ubaq}V2&FYSv?Nk4&BmA*p64Qh#%R>UG`KX6e8}JP>FxjVJD@Z#y!^G>c_zKzbG)VOyn6Rky+oh576sH+&_>kWZY+~>&bFeMDgoh=rsmAHt{!3#g}2Aov?<-c?`;y+3rG7=qpe6RhjYg)wdCxBIJV1-r`owq9tT?0>Tnfc<o!<jppst(Myin0g=MrV$3O8IA|!cd=#cjDtaZqnSx_zy7>|yl`_Q;#CjVoi3mS&N<hnZ7rG0A{>7ri*rP;%_Tf^AuVA5_9Gb_Va77wmm;gui{P0g-vHcJiB&|%>t_DXkP%(H@?gu<wjA+NR>A}@e=m0`}UjKgJ|H|0i20nB@YSQhB2rb9{;z^k#qWh|5q3+cp*42Ow`W%;EO3u}oLykPHaa;_hHzO`4;gRJww?`_C@yD4uPk%X@eFC#Ayb+_A2==&#|?S8R>=MvTIdBs-7KrJP>j+8IrMBHnug>_=nZ7x0dIm`OwHH)Q~HWcP9A)ol-`UYe(FGb8>%SJ#XZ88!SK(G-;P@D+|qjI-_zhUlx2hE5$RQl1!h`P2uESIgQlP;!txm;|wayG0I(C_6PNSTd(T^kq+a+ER5aHTPQkg{J6tJlZ|H9IW#<YVy`rdIhqOfGSvkw4+%nUe(G)pR;HD*4_}^_l3F+Jtn=bmg-}fRq-9r4u<PuQSZR@fB8g_M>O-i2@eREH^xsYD5+o9!}Kv<LnGYu=ZMy;x2n6279FD&(UmzhoYW#sOkoxp-dC<XF_)<FmRT4&ZZE6GlJOfo$|0ch`a=CNa1#QXw0rl%UD3XC{!V*DHk|(j<lae=Da7irn&_YSIR(D^b?oIomlCnHkvro5s>X9lH%l$%}kN{q1#f3gct;hl`S<p=&kgMA>HvW&|}N^`p9zxL%Pf5bdjP+I3P4Y5|>Xq=n|WKr-i|HZ+`hlgUIhC&Jl<{JupVM3ZzDO&LGL?lWUG^xq<omo_a^bI3V$Npt3#F{QHcybBaAuxK7kf^xj{g2Ra4@9#-4|ISb=t!2Q|lp_S;n%@VgAbD-_f6hybLXHvA^fI5i*SQs{_2^O-cu_gI#QC)LOjN1@aXaJL&*Z<on2Qc9sW_T;oaLIRi5BnYzb+G!aBL}1UT!o~bs-yQ*^V8Jqo^C>Lo~m;oeKpKEBBHJN+0AC}*tUp4d`E;&yl3m_)BpI7fBEOLfBldD$bbAlzVn?UQtrXie?~ZFg7GT(b}!xoLm)Pn>eZRBmQ+j#P9DY7Eil#3{sx`wg+|ftWmJ2|^tS8?+}vEx{ME3t4Xws=;Z@Jh+bm(t9kD_T^o+lfyhf%)-*DxuDOTRF6c?kR0vvU)%QbLyU$);X<yskrwJGN?r(WDbow6ycx+~I*5os5+7V3+2xja-{YhwIXsOS_NhI}C6h&$_nkar!L4&j-JznVh^&+uo<>V@tvR{0YB@I~8ydVN;!IM-td%L)S)tHoY1JcV3h|Abp*t2jz8RiP}l^$=X(T5R-=Qmkx|LRB;i+vb$VgbgA>(Z0&bD-*%b2Ym2^R*lDs`Tzw6u|XBP*lhL<jN3Lx=}&2ZgvknAZvYXfLfD9ee=t>1vYIg1UTgIt^xjz`8so-7lF_FFbc`wYoE60jDDXswb}4!GLFIrY@!X;Z7x2AwtEGTkl&z8uoMo{LaH2)5l9>4RltSp&X57CxHZb%_wc=D|*bI%foMpSR?@5%OQTWsul6!`;fjc8?${7F4cc?ZPZIU?q$d>AmKOz#d1b*0}oCCFQiQA-xiux!J2=SXP=j|!@T~IgLNm{fPzJOS_6oiH2UoFJuOOYuO85>=b#Sr#KP|Tu)C$zzeps1dCIh7LF#5!5ZS;e-dzFci+kzfF`P-&nUj4nf*3E^}r;3jrxVZlCn1JZTZy8YU#X9#DG4!}QxRt@Zbfc<)JUVy{~-%CAjpj4O|t3$j!td*Fc0mZQa1xy7rlj;VnSZ@wHFai%db#N~RO6m>mY9)7H_&ygnS;p}E%vpniPohgAIs!=a8P*1NjRFcF8MnUEGjOJ$&?PqUGeYE2ap1eddNTdq!RrR(qXm$-S+DuE(2hITL_%ImTz$vJqX2SB4vac?egHG8+>2e;)RP^7aG=&J4CI-pS8LT`JjJjG4O52OUn9)xbL3LWYDoIJgipL-0s;$$_LCz|;LnVqL&n)*Tv2gQ7J(e8XL0}qaR~GYYi=nNg%;(iJuTFTFot@iq+#z!ujg?va8KXA-5$Ra)(Ym(af><)=uz=FP0soq8>hl|dsIA5lLKSf%_pxX%)I-gD>QYvCa`%ipW@zm@%pz`qJcfXL{Vd{L|z)_>hf$@EnyV!hdrkXpa1-tm==C~_haB2byQqHNYM5ITlV#42U2s@^fqZ@L~@P&L9xDkEw2RmEpF2bf&zK&V0;WUPF5N$b0dtxX|^bYNQ*JGnnST<O^&Bf4J;oHD#N;7$Zh*PbhG$8HED;%M1|!cp=*E((LLVwKnjRFbM(4mvGqokCr&d{@6xib)xeA!iSJ><IIEXvXE`D^NMNTTFb0S$b6*qbjV*l?_cU$GDw|lG!YK_<X-g<+C`jRZhft1|4AoXCpJ6jPli-~_19Xp8;SLPMs^ZX_N^i)b_cn!EIU;6k?$+ha4osTQC`Cblkq9CP4yEH#-U`I0d`2SMI^)Ffqy1qkm0ojDXRQW3GmP10CP$j~aNd~2fefVWLC%vH3?(PkX8BC4r)SNk-hX1a<!m|oATFmhFzGV|>x<b436Fy;=3AkZ%^Z<6s_E+dbkVK0?g22OH1IQCMM)L~K~a>2n?<~0RT(9|2OL`_Zkz?F%e^RMEGmMeKsY(Z;ZNWbx}$Z=ZG#e}Ss3;~iC&WCz@;4{EpN)H!On)xhM&D7EFZg_9u|-S1Jw^?mU{g==9%AbHkc?#KB22)^~<JxPNz-+FbGlgp%S(EzqSE~2<sM6uh(0Ax@qQo{c!=TcZsa{r=Om`&Hwq=H~;kZ_45}m^B2GV^5d(2eE$S9XBhIJi(b@rNOr$PI}!m<Dr$~Soq&a|5d>Kx&7z`6p-YI{@JYp)3D9CQLArrUYda~(G&1{@&gL$#qU;(}n(j|3O*hyuoUM#tFPWv~bKd63orpp+=jl_VZICpb!Qwsw$@f4($qaW)1#uaDY1<J=FDaFz0kx|KZ$TV*;j6qdYqpk2Whf2Id&HvZwmw9=8Av9xy^6^*d^*w5b3!K>xj=~)(g2M%;V`16@mk<~sK=L<XQ;R&lRGu($W}>VUdq>mig4jv3jY=(`ckw{0f<&oQc=)|FjVQS<YC$cRe9-N5u7#Vur77RVsV#*XuZp&3j4(=olw}sOn{|Y-(7y-cUMCwDoB#RR$T~ahfDALik`w3B&ZKWt|Ut*LlRZBw=zHs4i^r~-5Tmc-NC%G(Y=FdG>~T&>xl*QV^sLm(YO!-`$rU1i6DU&0tE`7YZX6e6os}noh1>WLnLI7;t5eZY=D>uLXaaL=4R4Xoh)>OU=2ki@rRthSDubSt3d8h%+lk7Bf+vQLt@t4Bkc9{U9+2+(<W_(sJAc`ZLq8uYO7E)2DCuu5xG3$lQ<GHIiQ^y<{FyCOy(;RWL<!^wNVVOlWs{^3Xye7=nLHfO)~}{q?9WoWEZd2RK7O^B^s*IE-l->FX2ls2G|&KD-hV66=EHPX@CtJVav5Iu0p@Jb3;kw51AZll%m0VYl>X9BbJX*d93!<J6HTPv;1u3bmF+0^dgXlwVvYX7du?}_xoJ##oL+X`XYv~552F+k<wIg0+qjP3tY*Jvhb9KgQ}aF*nMpv+`aqG%s^eS^a+uH@xoY~v@43N($Y2*z<7F%N!S##!u!^HM@DHJ^@cEuOfYp3fTtyn3Gkx8%lM9v8$KGyCj#>7vV&ZOe;N1?qUy_Ygu_}MR_iOm&;r`FGkJ!B)NCb+J?wyD0;p_@j1o?-K&VeOVjIT#<JfF9CdnMEJ@~uYfDOsv2huFnGF7mNEr4RKqVsTHm3rb_#eGav3s!>&h(et?txcl=WAIM<R_`GyRifUa)lD%03yMQqN&!A;qbO&R-nO&%r>9Z?SZ37XOm|^m*rqlF!;<eLw4I?c>BpG!^Ky{aQBfI_{AR92)ooMooA32t$O0ym4@O7I6pBToYZAbK@*@L1M1k&!&z?CG-3#cEiq}Lr@ttG7*>Q1Sk8hr;w%P`ILY`DKfjc@L3@UQl(XTSM9i@&IqeKuD1G#UUQzAu0%@Vio>#9C3^=SqT(T^hn6C;QB4;QeQrz)H5DcqyNPIF@lq-3J!h%+VI5ZsRv2ZYHVFPt-7)6^uzDh34k=8X2X_rVXn^Pt<pY2Q(U-oqR8>BH#ZA3lUmf$3;{i;d20dM!zH*+vCRrtWZpcsn(uS#zlC#jTNs6-AhNRWj3Z9yW^s@pfFOjYu+4m0p+l>NFu~ewCXwAD4`<=U<A=zLj~R=U0?|1p(tbI!}8lDRmiZUEu_wRn}8k@L{X5%*AL;rl#tGS1CG%VoRA-gr%)0mPd)W!DF@`%-JIp#uoTSeGg^G?8no;#;%p{ip0r)0dr%T(lStmFnHTomE%Y^)*(hq1|jnnT)`P>@L+wl*2&mO6dHm?P>ktb)_CAxQrQhDx$5QqG)BOxe_#Y~iqIq?RyPs_VX`P33eyA>r+p~VMyRBUE>*_LtEp&D<YKj93FQ&qT&A3qRZr(P{I*(Lb4<F9lb|Y8At+b(14POJx2Hwk<YBAMYSFAvz1LG9cx}G=P%TK0#mqVq<BKlM^34Y;?=S)U*n0v!(lfE#e8T+2hwYZD4PItO7HX^lNbJ2Z@e#!VG-4v6MWv585v~hw2`5iKFSZl2C2g^ZFDbt;SZmOT#H%vhDf<UVQ%oU`w;&VK6mF{r0Y$yMM3gKln2UOq>2`%UktSOKr*G<dCecPIc^tZ!>>E1C>2;_J3n|(XmE<i}GBwnBD_UrVUft$|?wd;(>?<3HPveANNNPb0ipnf*rE$0vo1F0x{6<3qZ#sP0!fY#OZQc1!H^p2@%X)GIp4%K*;c2i~>(0`Hyg~OKVFId6$t28fi~59Mn}SWxL?`h;Yl0gpunhqzQ_U@FnP8m;`>NX#Vfn!ebv~vvDKg9WJ_l<;U43aVP4V{7@O<pjZ(^8)qO`o<Yvvde2a4i;by&{DiSE7*d_+~l6+89`<_Q=ntTF&fOwmhVsoxc-mv%)vH%3D04)Q=)Xc-R#4(p+YVOli<!nCgem|L$-YG*n!>4yfCSU<U;k-oJTUEC4T16!#S?3UCXs(d`SxYNeKW_4;C-Pqzz&6EOB2w9y7@nH@0B8&xBnTZew;)_Kg`GA;psP0bKF<CgnvBm@X52Bz7{YY`*{ntkdG{2!!lgo)2euez_6t%XgrN0?FhOn3=>LJLOE3>-qM13ZL;(hh?FFVE?p#ukklI$OFk(!A_7(!2-Xc3sAah7%80T;=Q-Cakn!(JepBDh}x)*(F@_6lYjCDNkF*+;fmGCD*VK+l!;#Uw2hAPCVq>qJZ+*194kDXfM6rGxa@2M8V|{CwE3keqVa;ma$1zD7MnM+NbUhH>oRxl@@Lv3#YJo8em9qJzl&`Y3AhZ6}|{j4K7gNn>WN5OEUmpsT*=H}HUo`{F!(D!Oh=JikT%Zs#TaLp~ynI4A0=%cnM21ILNh`Wwx7mQb$R&z1K!{wvOj5Or9jsGON4MV8l{Ec3<G&1kPu+KTwqJP*@+)svD}!**gTCyiQ86_qwBgS_+X>@i<u6<Pbv5nj9)Foy0m-lmpnG8c{{cz<JR3c}Jkf<IwD8BH$K@=0f~)Rl&q!`=abWJ)|z7jr%xZQ{Wj;`D(#VlPGS34R0i<&gZ~)Wod!X1u*8t85EP@r~JSPpIIe9JNBNg%WtEqraFdI`L8*BMR`MrF|<;dsNaBwCUg8HJ~WGyj|=kF3Mq1uf;qhgZ)lc+p6><M89!MUi&FaGma_QiZTm)&n-P3r)8Q1aa5;aSyW|JXOYj#!e>!cd1X=b{GRe7C@FrFCa0pL&?a|gyE>f)l0xo;%6Uq8>S3%nxz=qD#d1-e?OF3d0~hSH_t<fym6L%;)G0wHiUGqMZY?kI+fJCG0TJm9#QLDE+xfyX0~pip7v?#D{h9Gq&<k~x*8j*CzNXA{gO~ZjL=0`Dftf|7Z%j}o-bjcLeFkI<1_qjdL|aQYP|Iy~_zcC4DIPfc811v?o8#uio&St?es6TTrzl1vXLe*4{c1*)8o^xF8zb_q*G}h1#%RsNxR_h$q84A!uYE^q>ucXC9VX`2z=_e(&&?n;JHXap7VSOVc5w6<#vIYq9JMpw{LTE?dXc(=ENWgwnemen3w!{+*1Rf&#mvt<-@<WFmxbb;+jS3DH4j3__Um@X>vprjx&!|tsx9ymvt|lCjK-=yfovOCxnFq?QK5JJCkeEWm~2~CbAu7PIE1xAFtRp}b-xJwZ~cNSL4&uhO!P9P22lPi4Zx&eJ4_t=t_j}}gBZh;x85*z_SivJy%v(hEFt{8RO~Ej7$QN<Q;?fav+1+Io1*eUo;;N^NoOceGb_ccu1oBeGNfB2x)Cu!8z(mX`A4SDv7<Hm!`qpX5ot5}r7<-F!lu2CGp1Pj$O%s-f;@_?>6SO&qS!O^NqdIQ=B-1Rf^@LMU3FY*C!>R1s+Xuk_@lOQ+Osw|TgEDhpiq^`tRFD@b-^7A)O}VeNc4;{3xd)mqdR1HyR|?;V7EYOR)jx=MBrJl@J}YXl_{YQeTAVTLNL*={vQ6`Qmifh=4f-b`Q8ZFq!8kr)NET#4cf|uLfj}sJ2mE{Vl*=qiF=Si0rdd^4{)->*0o;wJvslM6nbq7Xx(D~yczlNMp$9;m54OOsiEjWjPq&t8i$NF%xX;$dbna_T${T56z~E%U`^SB^MRzv--=*~`Z~pE*zpN*oVxw^gg1iUM7VPWf~^z*$s)JQjfNRGtYxMW8*o79P3}f0h_Hfgbi!~jK{qCVf)NDhgU)@d{A%S}7;0<*J?>X+UgOE1C|(8+eRzeASFpCP`HoCjv{%cW3=zhQU`p{mQ-~4wxLsj3v?YhicQX~=IukZDngsI4_4cz7HItJQ7*bgozVI-%69LtNHjH@+Ct`iN_xumNi9NwDK=cD|t8}MYQ?)$}Gr(n4Ae~|Kh(6dxn&f|(z?mu*H#anH-2uk)wl-Y;oUWA=kO6G3BDCK;``=3=ZP43^&?)dcDL|pqoPt)l#Mq01&^XeOe4CqIEC>+g#i2V;xAJ|?Q2@#SHWdfmf)zBmI!(g@Uj{t!O`j=^)`Um<10MOt5wI|^Fit8L@lcfRy|HIaohKI{UYCnC&vi7FI9Tf)SIeq&F<l+q@+o&l`@~-`>6|uN^Kedx3*_~QS|&J``@{DAlkQo+?Kj_g%(scawb#7b@$rDr@Q2MOCd=FBqn8*DPZCN`a(g;>VM>HaOUQja(R!W&N@?*T`u(HAxsgFn3Jjw?vHBGk<hOK9Z+ciOVKB0GMm_zygyLu_O2om{oHcX=-Mf(<?Ys%UbVB$0#qSvd<AcW<2&WGm^?2hk0+vJYv%sCJ{*WLF1ZDBV1!!@HND${vXWi#ecmgs8@pLY_nIFkBQ+OLlr_l)%pPAA{N^BG@qu4%ImlifpHwsCIGgCvt%R85;lP4V>Kcg<9rv%YPemt06dxE$2cG>B)d+%cea1J#!#7{@t8~C8#=<Uq8{n+)`S6$ZL_*(wV?1E;PY`17<6a}==Nc;`ZoZoEr6H6Khf1bE?IJav=76XIs2J5_?zjOY9lF(zvZ-GqlM764(cRXx3w7tJ;)63uS$*l<Wxb&_Dqq^?vrmXT3)8n3bC}`ag;oOx_jU}Et_eY&YA(!g=Cx56z+!Xek`>%|2!vkz_tm%Q`U)MhSWZW{f2L>c4&S^Gfe1Qxru=bmsz*~fWI)%msp~AvEmtselPq5I%#iG#KaMjT7w0w?Lrb%hf272830NRXU?Nw;J!&<-CnL-6(&jqP}MjQhAPk?5PZen}Tj;|5ad<}NV0Ssgu^kJc>5xcIsvU*Izp?Bo6n$vX+-qh2UK>mX2o)vHFClaxX9H8A^-riwVNq#Wo7h!6$dd-4{$ClS~adU)Bgx<<(0G_J#NOEF2==;!mXXwZbvmqIrG2#y)E~K85D;gdgDNoZif<Vx5iZmrPUKrBZlNusKR9a=mXe=oUY_138gaK@MXLt|=U>W*GfY|>B$L^}dz5`j7TfUUmA}X%pr-`U|Hp0UvcG&nzVHiC8OJ(^O7hNR&1%=%WutmxsYp*r86c=?z^?YC)j_G3xx6Zhk9#}A!E$?5!wr;MlFC&87G#js!H-vsT?YSpu*|BIu+$e@Lm{$6v-?6FlhfWz)%cVUkSA)#fN-IrQzZAkm=AFfD{yHz0K<#AIOXhOGTE>k`O<->yx~$R7p=}`loh0WM@tNK9_==Dfndtn)V0LX1An^W$+d_+sEL?fAVj>NIsc&H;*f0ydQTi5l7)=76^O!V<+SQG))APo8kfkh85KWA(o>7S<V3VVN@8rK41n;6f(VB>Jr2#!{wB>$lt+qCL!f}OejoxV1_#t~w_2Gzpr^aH`T(cXjIOaeYG#k1~n_=G_Hy_4rhIS9Ji~&JJUqgm%rnkh8?lsn^3oh;MGGh9>GHzgB5F9nUmyDJ_eFu5)QXX2yit8m>pkB<PxeL{2p(kEQ&cFWzz^GByF$Z&q;Pj^&Tu|1hemkLBoef5y5atqv5MBG_RT&w(VuDTy<JH33WRQy<%h((<?fL^+L0T7<%exAwzTXpaq$;sE&-m>PL!3`o^|+rdngs=Jl+urJ=Ge#XQ{jfxx=aqVBcoeo1mb<Zkt^ObGE2{(XXJvwX?w?TcLUqWSM5RHwhs+WfI!h6@JF>qNy3fgZE3y3PugeQQ((ON$`KM*!?;$`vl#euSc{sXFCIl$+-EIy+WOk9)jqPOlkIzttJ!TndSu<NP9cchUz;j9F<m1cvfWERNAb+Q%d5jA_T8YWiqsENpG7GTi!iF=q7F+x;SByxlPE}&xMFdUy0y>KIH?1dC21A-beDHnuhFs40vq%Fw11iR>sm)w4j^J8jwr@8>6>djW*@?$I{|OZLK9mNP*@*YY`bK8ys3Tw*4S5~idmoi`t$4jm*0NQ-~IW`%jZA5RmHu2!PhT;p%zXm{qsNlG+OYqdrceKO#UX8nJ!CbDktA`c117VcrJO4M_KBUlPWaMD^I`YG_E&EV9o?w>s>BU{-$=gvi4n75)^S~9}uRj!hMf<$o|y>o6$CG2_R@OJSee)bL^`-366YqJSJK}|Fy&uvN7RWQ(6OSRjPyqDvO^&^%9u27jo83X>Ej26Hz0W!&iC;TTol`NKGIHD~R3;M?2ZU=$R9vzs@C8uL;a#23T6{7_)V>vVqwfB2FM<7~c<WNOqL<1c^j}Wne~`)lQKE?1ui(J<BF-aOc<!+X%*zvCIfDN<DaG1}jYO58Ym@Y3T}z6eO`Vs&dFWJTh+=p1BOq?5=g3*yj&*HaOx*FnrWA0!V#D24jz~`{PG(t(-x1I%ZV4C)jIvFamSTaX|r<+SRD1C%HBZM~`aJY>TR?M#ajt-xGO53=usFC9bAjWtyRcfMQe6aZ_LL#?H%O(b`*q6wli}KJlx;&K_OqQz4dHb~f?dG`7uyToJ6Z?fWAS#iDy7c3HLT2#prO;WgCrAiy&g0R^WZ++NGf9uDswm)8R*$XBD)5qAG(+lv~vODb#wy3Lyyw|RlzD}QRF`Bz4pKRDui^aGtucdR^-V}K%CXo-U|Nhw&;TV>pUF$C#g(4Ei}k=0vhoxA;wI6GIm@LW7n0ny^RkF-X@4%}MN)2DblNZvUbetl}#^<edF5caW9*ApwV)AODh>iUp@Fk!?+)z_U>crvZy5a%bFDJM46R9j|y@S@MI*o|;)Sl|T=5q|FrJnhcl5#V@<nL57ybG}Bw3Fh&ad(QvbAjfr;+Yw_Vr3X$0_39Y|M8Jh)n;l(TBpps{S8b!+jOd<r?Afr^X@U~kE_|KT*jL@tT(NgZNzg`QtI!LvGG}(Efc^4I7XgOS`a*@f&8JHhuq<OnDKU!O?Mnme;)+hm=rbKJ_@#GOM(T05jyAp!;c*8Fv`3D*i0=I#E+pB*yb8s;wb{58q(`^fL<g|q<Vt(`Sf}2xKxH}cmu9;2tJ9kuXX^*H-iNq4orn%j2esYXD^9M>#`7>LGxwH<)n-E={N3po2!k*ZeJcuG?q%wlnInG@*#~6a0Tm%&xTX>SxuF8~Zc$p<Ws5r7+qAC*TcuB|QyNDCV%Iur?T%;P{=HvgR_SldvlnG*lAU`W{#t9>%Brkp2lon!;Kh;2>6ogMc(*&R%2!_HHWzM*g9ls_Ny2P^z|*fqt)_B$vO9dKMJL5w8=B6HtxELKvGvrTgHi(78%)PYuu=zIUE(c(ZRbv}h7?nEvXtB3V*&yCaeZQUY<zzW7BID)u~e$(nFdmCeX*#$X&*pFGN$BRP`3Yg(J^R;90PO*JI3>s!g(`;7<PQ6d^>I1-^j~yrqZo^d5D{F+jZRr_L};7sYc^`NL&{?%qrd;3>r3qMo?)$hi-@zqyWYFU{Fct#A7tPWMFCuf%+uO9Nn&QPED-~gqO#q;m8DQ2o!vBihEeW_n$bI6zAoVv-MDDLdTBet1W1=B_?d2j1o6^1=i*02g!~57n-3r8yB_{Qxl^TTZ9-PmCq<<-w~U-<M@Ez2ca)7d{u_sv&CAqaJJc<se9n*=@-(&9sDcYNE`F`XjjtqIaS-j2%O9VOdOm&#U0AibXdXss<A#oVCS%<{l+fby`?rUsK08-v>(YcPnosL{uZ4(5FDVtlbm%nlHMKfSFFGuB+l=n2hY}KGr-ixpriW8KF3DzNKI{!`K7fbl4Ov-UfHB}q{b;5;z@$!>dSQI)XPJ2W4d$wmjw#yoB(`vJyP4YYPgqreQ18B5A96?#;5FtFSi%(pS+-CmgowHnLw*fD$r*#u_a}XGf(KvWS?5jj8Q3;g(QojaQ`YeOh=|z-sPZs9-W6@Akd5qe>XNI3#4fP%IP#Drtxi7#P-W#qjGi-zbSR&u<&_W2NCznGz>z|D_IhRMU*f<u8O#bc$(FI#CQ~D8DnmerFG~QWyO;^kUk`a7eOa5Jc|Yb!(U0_W_F4}kz7!RO;f*`EtuoZ4g9#I+Yt~1e}4X^??pmQ-0sahb=|ymmS4%&rKan8UA$kDRo_twCgzRLR7;em>3?#r(yE|D!YkuEM{n>N<5b0-a&85x)bkU(9@?_{I$Pg;w(Y5X3`^QD%_J~K9IXrz%*uq_->phG$k(><Wl}bHU)C8+mHtO0W9y{gHIy|g5MCdCp|DefOfgjbXsoG`pO1iR=_8ezZ#SBn4|%azZbXJ41lXPkU$%2ul+Ju7p6iF0)(rlE?WsVv?VUgnVJeb~s<byRS-^?|Q++*AyVG3wSAo6%cC`CNeZrAt2ifu4AnS)f>d|O-zUwt)O-6^gI(Z~X?-OHBkRfW|&D@H_WT?SX1%!wzk}FP6%dRLB{(Vz!#Ua|!167dz^r>(?{Tk|pjr>>{E+ri&bmJe|EnqHx1eRmyO+j6>&2~y>tGjpfdiMm0Yg=V^3%-<B5;ca>E$`01^(vXjy*d&XNCiYlAm(Q|?j@^c-E^%v?<HMpZG+#x2)y%y#Jl+Yi;+&G@A2Ozk-YG9sxw8ms^v<hKI*@r4pAl488nE*S~4Yk3$;LYz==X$C1IRN5G1lFHaIHs_Q%Yhsq<c*_dGzb4zUk5$nTUEhT<FM_lbA<QlLllt^)0ng2Ha5Fl6n;^<i^pTE~4OSoq|9Lq&gd5;Lk4Fe)6y$U2}(j$|FssWQz^=$Y{e%$NQEwF41CA@H+6np2pAqy)p%)s3H-<4XpN^kPWwj~j)`R%}W5R+WhqBIC)P=tQfFTC8_D3TKK=it|AJ=G$tqvZ97c1)6}E3-B)t)<h<Cko8R|<DEC9l_(xv+VLH-<5M*mhC?MXq(M>}bRt`aJ{}s4a!}wI87!tr44Q|Wm+#tYK*L_FmlVf$5yVrSIW@*1S32E#1BKY0a;E9(sSC6y?MI4^+7kp+3p9-;zQ}=AE!g!$e?a*Nb?t;ngq-o2?>5ck|8MWgdJ{Q<@L#d~vY=(X441(QkyeqSJSUG1LIX553I+nkyUvRLp027ss!wM2uoY#Wc0Ej2A5-03UDfq{1NrO6d$9+yLfe9$FWLboq(d)ixy<GQZ@rZB`Eg&)*$?{Lu)!Q(m=X7hA|FaAf4VGe`DH=nn<#$=AmpGy`kg|~L5wVhvP{pB%*l+Kc^^^LbW#+NQK)vYRn|=yRVf1Qn%#J3QWb3TCoPu1;11b@tp+-!4i~|eqSVc2)5#*p++}j;$o5ceqSX|#`x*}K4`;+BOM##(wg|rCOlV{&MvzoX0NJLbF~vj68(1sX9!eSJ;9IKXM%DF}3H7dBC@-Go$J9M1{!(Jj(^-mm+9vEF`ZXrW;H|66vEEW2re(!5?C47nvw|En4klHrte=`k4R>cACPQu@L1u$dH|ht|q%(n24G!o4oak@o9s;NcTKP_?gtZ^B^v#`S6@-oxQlT2+k}Va`G?Z-W-D>{VT4=MnguC<e`_+?hT-+v6R{aPKq=z&RPQ=<zu8ox8=Pj&ZbtkPzvq!sy=r>bQi~aWORgZts0u4x!a$|%=mk2gjn}*3(42Ij_bm%6o=n|==jdehF>Ivt`-cj-Ff>fXf#~EBlHI}1MqsFa42WpZs+iKJU=R-8{YKX4Mo2&Z^D@@K5Pa57S5w?fTptNivjKguW`uixndP%+I3&EJP*Ytp#k*tN@VpAs>*@^F2Rle<grjqn`4XPo-Q0(QA<FQ!KNVk|;Nz=(&;WNj2s!KTzgUJqiI4BZL8#Pk2vzMP%hcWChkjk4datUY4D-C#B*}@*yRtjUwA3^WpN&-_$zl9T|(NJxxkeVLAlbOrg`jEq{Zd=QjSl+CSTKC?wRYSGed?bbaO2JZ%Vt3=hWLc5wGk7%D%?Q+@K^5|3(Yk8oFpR48mO*x<CA&Ct>87%oQ%~x%A&+sUpWKW!u9J_<bOwis-KV<IZco~9P0GGO$v1ZeJ33nDfO)ct9jn&GhH`##8<(=39gHZI6Hj>7@|h!#jTC#&KCM)PvrOG+zd(9@HA2sPyUKF;x|$X40%uLFXNDjCJgv58zCklL96pLxUb>^u(JD@k{YX>0WfGcQv(aLVxP~Exdw!7%kATF+wT6H$$;5thAW&wL=g8L<eQ+`{qrm1<@JjZ6VIAwwwar=yb5L7pWZHQ~TKF((3f5WZRhMXLPGHGbPt?SlWEX#S1clvQW3sU|VG{GqoZlm&`G+7^aUfs1hmFK48myeb;JZQ2c}EP(vfm%h0rPs;Zx^#(ceof1+r?;E^seX2?x<)Fdh+qCQ_RHTx+CVIHyg}EyE_y}Qo}E$x!Ll)K{t$W{<``k7VpGvE6<sS<4)|KR&cu>aD*X@iRx#Sln}CwrV@pdKEVc|PCu?mq0Arf*A{6*MKL%&&~^vW<$vJ6uJgpwEc5#-wy5I~=4qe|C<_x9VtI_H00)kh!ODd{MrEuvhD*y9S2whr-!eR!`^}x3v$Tip4mw7CBK8UXlDQgh-kjo;KAA<rjA$Y~TMex2sCiS}4Ay@-LmLK~F!%>EWlB`(4L?jq>4;K2G@*6NmaiK4f(xcZaQVu}>5lQAg!BF~ly&N04S@BS-o~)YgKT9;pk5sedD4XL#{$k5NaTp?_|(M!OoFfPomVm0?r^_dtKbyGBA=R69G!+w7}ZH1N0)^oVseUESR4?(A{@H|K5nN6$3S>B;Psb-TDP;wg<1a|fa*S?5#jAyBL#1?Hg@1il`SJi+#T}P+V$PS^ark1{tao2@yXSPMfuQ3h>$zre(WpXT9kXj+$F-@I#}Z~@mL<l@)N8@;A6qxz?zfm&h8LYE1#{_=sKuV;YYE$yN8^pdHEcO<UhK;9K7s-29NR97okssRu+W#yC~}T?C-<|5<M^;C5=uZa=X%r=yI28*r$I;<@-a(qZQoRzNOU;D{fs}cZ*5znN@a-sR9=0ha=J1U}P>pC2pqGneE8xzPDNXR2vi}g9sK_FA{_gfHX*MfDeih>l8%|)}GxoYOviyD&q#*B2naEtN!?63`;Z<!J%}WP(K{9iWFX2PETy81Kj{-=9X~!!h-~5&-g)~Y(pmJFv^1!1LK(#(}HFGaXSSH$r#RLfB<Pnwh=Hn+^TL(lD&?=FB(+zY;35K2tP!mn$t|k0_9D>(>uXPAL-amw6h(KqD@1+Ddnl=u{3xbASyXl@Z*&xaB0*SP@nWAQPj|bO;xk>SP~NHt=H|{6%<g1@A`RWCe1FhLn5XMR>RHyNw!Y)jr`7hoA0BgR+y59N3pB(kxa=c-N;FQr}=Ter$c07BghuJjcy1r5Zth!osjrGpOfc`+MNZ9(lrOvXdQ=c!u64)M78%g(ZBQt#7+ImTTo@>^*R(V*_FPEp%mf@JMGMYyuUoSJEYAdtPtx(22I#*@PMJds*nnx2qH=O(JK<wo%eBdjE^LDx1R%VXXjoE-%i27glz6~KPTNmTDS7g!5OB3>r?MDW0HYbdG{01C}AWZt6`c1Bn4h?PTn?&b(;n*54}%PPe@5Bnzk-m2CC=-WW}JP!xRe+`jaYP`5{PtMqr4`uN#s>z~z1keoZRU;IW=G?D59mHjPiAru!k%M%iDL<Y?ZEGi_L4-kg&}-L=)j4(?_9rh8osGBixl6hlXyO2?M^H=2o<UX^z1<6&B7M)URJZIxM{Ws}i(c#&L5KNHkjiTUNh)Ht8M0et~;c(eS{b&0+zyUc=<^@=k1@*eT1hGk|_x(zsmRIntdm|SYfI#Yny-n2Xq?q1yhRw(e5cH-A%ey}OR%ReuF`|$h4XYg*EE<S_T?L?Dk{2Bi_f$m9V8-Hdx_(rSXo5{`9V0l6k1V3f=3p|8sp^m_qSh^B@p`u)5Rpp`FP0@KN<(cDlOL?WxOnHtSquF@{Lr^TX!01(UM)KE_X5@Sj{|Q13YE;gE*4@Y(%n6!}w8uAOpkPh;1~e2e!5`tY_-jZcn4ni+lK8>+5NCW~u?-FyONrJQ1Nx`5zx(?#NPJ&Y;H6n6zMA;~X(~*&y)#b!2sBQA!v7b&gjn_m!>(xeL{H2{^Rivc`(4qW%@)JXqF9WIUNKrONAuCL+Y#4`<!IR%wuimJpy>3wh3H?NPA%MTr7SQ~q--72mQPHI?^A&-qhAqF!9$?Fycx9HErro7OIm<#B%K8wvv<4l8TQnxrviEq1+u=p=>bPQw&bSM?#O0#+NXa3a*hO+', '7aaab2a8b8fa030f187b36dd88dbd7444157a452932d407c7431c0b200772c9e'))
