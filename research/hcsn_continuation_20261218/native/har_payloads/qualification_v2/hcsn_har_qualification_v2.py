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
    raise SystemExit(run_payload('c-pNzi*nmIlD~p=)zwjs#7NZJGn%?=*4fEjCdnn9+p3dQEQkaxjwzDEhhM4u`*k+}5~L`_nVd6YO9ar}Xf*nT2EUx~%-e-`!rhksjVRphV<Gahi{)fIA1x;RsyXI+advUG<C*(s$)hj`Jzj)K?B0#+f@k*4(;0Ry!hm}P09aGk`;4cl$lOeLB1{YWk35N?-zg{?08<vp9-ezJuE;{9XV^be1d2FFGEeM9T)4THq)63dF&yN=OJbj;nMip?K-o>nGoK}K^!O8NpkpvNdt^JFvp8X4T!<{@5o>}G`;_`}_!{PHo0PFHe71dL#ZEwn<Sz6@_U}2H4Xa@uPhomq5=FwJc{RB@8cr6|`3xrG^MdEl;3xNSlyLv-BH&Rj`e#8HVb3pT|NZ-`cW>Xkef{d{?T7d7=MTSsdVT5s_UirHH<zEUBqO1h0=#f0h!!Ri7r>7%*D+()XSuf%dwzX(0iSnX9^1foyTOP-o|M2$`)+i7*4KkV0D?VS@gTgCrojt00FFEf1STn!y+hzhD&QBaMkek;aqs3aPxD;@tFz<IbSBZy7t7_=nQkZE*c*%Ka5`Iz=bq0e!{ul^8~J?BC)?R#I2N8an@)%GfX}zib~>MOZ!w+u6?w!Tgt^A=jD3-RuqoxmPGZ|9zKHDfQH_$##42o`j;1r?xk=_?JXr+Gtr$685O~gVxpYQLJ{--1<(&I|z^B2?al|kfPQC4NGM$Y)9ysI4bjl}-1s`6YNw{D8C#d5fYmXq^M+qD)MvEf^PM1s16M;7q!^wQX18>g9!O{Z;4rjAqEPS7j#}jWjbQ~w}$IfI9bUIUi!TD@D6q9EW*btGUR4$g2$q_1j&zVjH9}a<3XTcXs;m;?*)?1F9(a;--*}_}Q$Fpg$n0Q;?^MmEo5#H9}Q{NwX+wJ#L>B4?264-dCNpN#?)9g$a^JAQyOeTIX37i=ZW;5RzFMz?r$q45$oed{rv0Vx=nT_U?;b^uD#1OQ>j8C@#ACE?!sA$GNo9h_<f+~<0U`q~{(|ItNFPG!td^Yzcd^=eR?!hu~G2V{3m`;Q7*z>kPfIsw?Qy-Ri$hjxx^BFXseeIiqW9)sB7Gv{Y)4#X%#$<0k&L#}B=Dv(T<G}~gV4284xq1cYv;efgz}xXS77<I66#CK9OHkMGbsX-~BrDh+xnF;c%YFLDP>ZJc^s3K3U4Fj2Vk<VZr+xS}n&b0pAR}Pnjz=XggoXNfFF@z!y$i{+6h_3U&2ye*{L$#pXMXXRiWM{lpeBpiq$fv&0ZZ-J5BKbEE9NkmQfdRQQ?VXx@X-Vx#Yur+!#oJ%5E1um9z~YMia!|-bHV-xC=-`imSh%c80^g6qo$v*nigQ#pJkW{&_y*7NOcSpv!7wkJwmFUtS|b^*|49H3*W$)CV5zZku{N_)yYJVfi+FQRQ-Z19UYQ@JQcvEKe(4{LmubA$@QiW|I2n<?1w(f!<#+t8vy(47A!Ld+s9IaxF;C?z+N(o2C#Ela6A7qE3B(tukKgyFoLesDzd<{o?uYj*D?FXAb7m){g7INCxDD2oL+O7Mwo`icpr%xI5gy(FdNKF?s39$F6Th{InLG^u>o~{>ZuXz1=9c|IVhY%`n9Q{0TZPlK8Y;JEo;(e6LTiez8-F%3sG7j1u*m<VQ+OGQFs68C{O!r;A?iMRYGV67+k_zT&Rr4H^Q2k!bJQjrMm-rCCm#Rdje2i0S9gYthwS3zy*9pd$b7yBw2$YNp7LQA5<`5T#9B3u1$rubB-FW$;kf?v5+*Cpx&M-hjQ~3!lYP>gGqYDi1TwcvZrkb$^9C(^^286e%LssMnu$XLurr$EfVHK#9ch=A1;LYY07ggJp)>HK;M)iO@buPB1W9!PI*~#W6-&jZN8i$N`sXvIbfq+McC0X6~X4fF%G1auh2H<BNd;G;YI9Q!1(6Ilgdyx!voa}0Y#a`rm>NL0J`z40?=z3@gMcR(1>f_)Ue>>kRDj@cYG_N0Y)#(1G}AruY-o+J}h>Oo7Nk()xgifpn#{bxCdzvu?J`}o2>FqfWgtegJIsm$Yg>AW$ejsNdR!~cS$5zF5(>2&ONyI$-T`0#3OdTj?tu|^RS2LC%zd_P{dKWz-~w*AO;)`FlLVfkRw>pSQPh3c8hd;!<7IP<-zwLOZM_J(>_LQKDFc6<^}Qzcc|*}`5zzu&b?b$X|QyD%H3Ot=R}0ifBo?3?f-swFFlg$m{cD`QJ?<#Rz5=q<=uyWU4B9}4c0(<E%G=00txv2<44&(k|tw;zsAtVu~8!5yn6*8Km6nJ-Dm71LoIMW!Kb_tQ7J!xr%E>a<Eu}ve!IN7{N%p=@ca8K9Pveu0LOpmfO}bwG@lTJ>OuEzx;`twNaX11iA?sMk0#F7+6haua8JHQ-r<JHHTopC$l3#6sn1@6(-G#keFhp@khqcF>oXX*4>4-St-C?{gmOX44ncDAK(dEW-|@U){2|OCW<%F1gfV-b-GpSZf}qUFcpdmA8<IQF9uI^om(aZAPGlXP5&BEJBnzKFENHQ9_BMtt=vHYJlCu(b0+Sw|ay=t(u|eixx3H}M&Iy<)jH6uzbmq4p=RdK^MXO=q=E3a%n{%HE-!^$zJE;|um3ul+{^@CtFw#6@`w~8(YT&@(6P{e<5uWn)Rwg}VyoK#;4Mu9<3ExlcB5h5T_a`@G4q^dIdeZz>wq6b)V-HJ&x*mF#z)7q3Et`+x2oNf-s~V^jI|wQ5QFQ$bphx^aIq0?`i7V$y2OI{U=m9(zccIs8peG7{<u$CB);R-X1=hB0_u2a-hOGjwqa35eb5#%ig$-p>&I92ZFeR1uI{~wj!}^BfCtCq{?ndFQIPkd)$MC_V<OORe#EP&Sm<_wQ!?kP9qd}!yIE|9Dgi9N@TT~Q|PI*C<QjN6?Z|y*SB$Rr+yYyl=?a%QqtDp8%)8yVl->@;;Bg<rP0$mt8FZcDPQx0j@xS9za!=#Q@Y%Rd}S(en-Qduh<jUX_>z+w20{0MfHfopREPC)iKMQKqxpe&M`jQjQ*<q$Nj!mpT01@(B3e~TTsAE-1*?fL@XLQo3sf?w>wV-c*VP_VoNopu9+7}*2_`yXg3LJ#)RF7cI^f`L*fEUy4Xc9%p2zY#7Nnlg7QtY!oR{p_6I2^R*sTVMo@J~q%$x{`y(dXib`*+p`!gH#K>Z_K75h^CX2MOqdvav5{1<}|D%2y#*Mdms#YN<OSUx?%YN)h$5P#voHfDo}#6`8Kye0D$(@upt9)zy*9=d6gD;Rlg;E83|1j67RZbCtcUdMHGMu0c&BBoR=w#?AcW}gS%k)ushjDuv><UbkPpT4s2f;-^R&(%mN_M@O&!+N4S9^n=q^hQL81*l0Reu9^?7geiz1qXV%DB0IQaLwpg@bNvjY(abpmF6xn-tZY{v$6KTF0iNUlzFcaK|<!Io+{<BInNU8;gg#)KcvJ%u0cusjkj$xY!(jl!GSgNy)`~ZQlM!hDZ4PLBR<x4i%93?klfyz{&u~CY_9RZC3ZmffOj`o22KHG&iI~XGe+YnhOfwahD2Dv(HAz!%#%gAaWuzN5&7J(k%w_YW^sHBt7w<Oeq$Q?61-R^6%r{*=IF!!E<%X^bX3+62UtNfat!QC2~hz{AS9P^_nt0+asRbcOMjHNi=XW+nO$wLShN35>TVo;Y2(H2oITHuum0=YqbU1Om%m9+Q@dar-HsYNn`cW#|kTJ$<nJ_;}S(@Wr^{{BLX(cuuH5c5w>8-sy(^r&?yCI;+b?-atiCqV>X3yj>(>K(y|JW(HB$PY&sNOgP376)qeP!m{sU~@Ms8+CLuoA8u^pw4!!2h^a3QvNLdEFp3iS9K8g49)ypoqS3&f=*n{4*F8eqkDeT`%U=^cs%+@Tgh3_Xfx#-+lXKBQj%GL1CAB`3Sw=ijZkGRBtC-)m-0C&WUINbOYqpo7)S2iKnP#0%*sI(>}N>|oL^C<m%J)k(^VChH$iQA;qBZY%<^J&m6fpFkbL#v4V`(i2uX11`S%zEq;mFsB1CB(Bbi~<Ne=tBS69Eb_p9WcukD9orFF!Z^l+P)i_$wSyb8L#7hD-2olw~GTkwrAr)8m%gt@>nG+jsZH5he~#~MMFJc*e7`ug*G2382d=n#*oLU3T2N)Tv64AM*h?N(TAIv4Gf%IU~jdlwy!1+iQTH^`o!>}^=3TQ`euEE($MtM$g@yX?E?aS1|>WLh-&x&uubmZarvktbD6qv;=!{_oTTtxyBwfyxHjak+;T=#g5lo+4<KZmf)D6(a$93F>dF0~W54u+3>k%DL6JBrrTgyfMzFlrT}}W-j$dkJ>Sp+CHc@D<bf8`XHxzNfix(YC<p(M3M-af){*XlrmJ=(wA41ifrOJNM-Wu2KbPR>cNiZyC~dN-$P(fkt9)GJ)t9N{UxcN7vWy0d?%iC0}!3${CM){HOXPi--THcudmNu|Ni%PuRgo~`ta$$K7V}m`Vv<4{hPP{ygtLjC~#gT!{zK^fm3KEU+W2}>DS3xxqf=nQ@{mU<pxYyZpmn*j}p13Trl`sdYe!_9ULzN18sm`_6GagKEbE1xn1m2z0qZ=y9vQgV2wch?zbRgIRCr=CABwXHBKpddUCyFpCW;{FR4?Xou4CZouq-Tqg<f%Edt~8sS@ua6H}Zp=ThUj&q5099|{Yl!1iG!!6DGh3rPZ3;FCi<pWM4KkEQiNoej`1mEOkQMZ2a!7DE^syViWJ$8%v(AWQXKI?2^%x|%{S<Bd#H=*J*q1{7=r*;1(^K}N{viBGC#3hGvDE!C1?JS2Y7pQOa_d#%3=1*rh(O!A6Au7?|&QqQg*dWBY%WL%IMJoQ&z3ofZV^MQE0*n#Ra$E|P0<EASKgd|aSq=_(&E;jOLR=}bWKx|TE*|5a>TGvX~A`hRCiO4Qw%VP}iu*j`$t=JUCu#86HER3y2p3(q#&Z@9hrY>biT`mE#FxD|m1yz2ig1{P@_U0(_p)#IYCM5J5aKwv3If3dS36Gv@gvVBSJF#k_Xu$2Ue`7Oc*>=Lal?4oS@j_D$PT2ZdAn`!>gn0e+sWs8q1z5${^swtFySDX`)s0U1u{hC#m@Rj)HZe&bRT$h?3~fQMtIU#FDIhCXR%{ElMhQ$+{Gy_2Sph?S*g=OpKbHTb{y4JsI57Eyb&=?WVNSIRWV5%zee@vM*lG<I#$b8Fk1<z;L`NU@eo@{Do`A`Pr&6z!su!a$FBCK6k<5wXY%DiZ2wi#H4*<yVYC2q}s5}K-9YkSGC4K4>MzmP<GvcdBFXkZ{`)Stu+Vr-*&~!odxu~h!rcX^%pw_;wl%&!)$-)-3COJx*YDu8}>$-!~hV+!!LEw7k(PMS+{B66_XJ!qU;ZM+Jz=MfuFj+<S`V9U`D0NAhltz{HIV>tWzTaCqs;}#=a!R>Ubl9lBsx*$7pVDV9BBQ|b&Pd$IjQzTmc*kE>yTSp>$bcc`KHks~0MM2qJ$N37)TBE}4i+ZS0#M&Nu`}syK&kht11AhskT+?SQn9_Xgx?V7Z6g66$g|YjRG<3R=fAEljzGJr3lgi^K8>M)5c4^*T;o|d4Fm@Bo;S9#Az!}MHiS%cvdu+yhcn4UATo@ukV_W$l9D()sF(EClRdF}n?C?WlZ|ln=MJ{@nh|6qGIcU%xJ=b!AZoMjly!7ej%j|g=21`ERQzUp#SGQK%tT_Orz$hIc?C(HYpOv;@<X2)%3&{=Rm}os1OPxV$xj60&6Z3=w7}SMu5r}}4wO8(XtHc#&mY2lxpy^imr#@HMDNF<uiynd;6X6NyNXK`VWY`9rJ6NtIjuHib?o@pK%dt7w1S4}M~=Y4DE9umg3a7hvi&USxjyrgJt_-h36y4{=a?o}IHdHW#sOvW%Zd#uNIjF3Mz^1_{MJ~}1M}WFaC9+lV|d;;LOA+<gbodye*eJlp;I17H^w4TyGd_DQ&r0&gYz#3k|0}qhBnK~AP67&GJe%6thR2o8UrodXC3P8v{E~w$t0+1Ut-hql%zSzH6fqYj9~NE(%9EJPtF|qM00QZJd&e^FVompxIh?{9k?v`u=ZGN$t|mAx-MB6Th#>v%**JrTum_;^sFH5hY1`z6<Hu1#yW4O$3q_q`|;LK-h@i&R+$+vvUFxB4Gv3*yBd>rphzfv)i{mnNYpiNK2>B;VbNCTY;0Bgq^|r_NrpX-!$9N(QD`U{NioPB=F46-sH8hZt{zzF8~vckfd>2z4&V~W>slBEs?O``B9NJ-RM|e%Xh*0dKx=)AWYd%QC}r3>zE&wbTjnb*1-fVN#DgE+0104AVG%SyeUoJK?elHL@aD2eo)K2I5A!{`_tg?eS+n=Ien@^SAkEbgg?NB)#!YTjib#nXkI6|k)`T8aD-k94BI~mf@8&hHUPw1qpYI+tn8&+m62=tmQbbjyIPtW>FTKJ#e+pB}#8gFWa-<EbjL{k(QR#NrYP^gJ%D5jUka~6ri;w5=W++^P2L(m5Tw{`-I=T|B4&63X&TohnNO}?keN`-hes+wNMldPN<Qz<>eX1>SNg!@r>P3iJtrA1t)%4&}agwX5_%_XR#H!43rKklpD1kMkmH4ohM$Q-n--tEP(vr)%N>En@R+Dc{Q?8YYtgRE(g(hbyUZu+=YO?ge&GGb8UHDW+$t0|ai{^y20#Zx|a*|XRjs_LPhU&lwaxGeBt$}%^h(I5`PNc#zQMeFIP>~O+rctA{%!TU<S@sGNA9^m2Zjvl4cKh5iLPFVlE6?h3+bewzj$*MdBU@&4i(u^Fp%CuaV?(ga`AFwXcuD5Vuvp#p`Jy(st7e7vuI7aD9aKVCdKu5S8VcbqY({xClxYMqOL@T}5t|hlhaP}wdez}6h<vh7BO!g?>Y<tsKGRd{f~FOEeP^$wqB~5fQtS<_-37d5v5w>DFjmjSK??LZWIWzcO4fDJwz+Qa`w);2xp%M}D$66K%GHltmzDs;@vxJ6K*HJun?|Yh3JjtM2OdM{mckml^7b<=VTb>NMI6#U(vtY?<0D=3n^V?gO_$_!`UvIm9KE()!+$d@hK!iip)Kf`jS23Bgl8TAe+%B>VaIVKlyIPv@WTWbxtU0Wq4ab{i_U_LT-LV|T%<R$$BV;@ToM&kE8)7qNUl!HRh1xWq%e2+9S;FJCQ&+yf8<`2+5%~&U5~U<HdQ&Is6NWL0;DxXW8;5q6)GIoHytJXqC2oqlCo~e<)+H7(G2n4y=)>j9!os8fO$OS+b{}?M+uOen{KFe*UrM@Divk@SmyIoaHVSqh-c;wk(r3^I_m5FfDGvTpHF+~Tu$9sc=6zgv|yL?hhD0X%REurU4AaY03=RgJ2W)M7zSi&{4O$r)D`@dc_J*DLe5AvS@opMcaf<+UrpbPY*lpwjlP=suu85DwB)8cPOSB$0p+=>QkKvZk1h`ia_TYOZP}Q=6csh>&Iwsubp%7-4BmPT*TgPUACt&mnx2A;bade4HfM?*noo}2jjH9O#VmcKA=mIAL7;>ZQ|fZfdq+`xw?XWEr$tON@MFKTZlHNMqz1_3Mu@e9QtG7+ab3z4x|Qyw!WNPzRpes7%5F-0`^raZv3h1doBO`YRR=J#gMk(~+^Xbzf28z@zQ}H#r5pnx+3^ejdQ>hiI_2^x4%~KVsN#F+)<O?V>Qp0aO(!0TC()h2gO<8gWqb6U4UFkOKjz>lTt0+_HAFou;WmVabg<L9L;9od#yF^ZI(YSkQ3XZsyLje{VaUi0nx#(WdtprNs}fJD3CpKkT|DJI%05`w{1d)jCoQ*8=nV><-|FH3)CvzAcX(dIZ)c4V$hTjDQ;!#NZ#zS0HgePpRIbmq$pb$9q6-oqjCaQ{MmIk7myxY5Uv2ujH^sWG5u<v<&|b7hn0bKaFk{qs+8(B&|05%uiZcB3RZUG@cf?Wnx()dd#1K3bdB0M&jOMCI<$w%kfTjSgl*N=b233WMR=0KMP%fxIMEB{)eH@+h$T9ggnzeq6Hs^pl?JSCcWH1tgVLh6@E)8JAdU+cyH0%hTR!YXewyqU_Lv&hlL0|QkO}}%r)95{!o1;MzrzeMxjCqk58s92mQQ~4w@Ms#w<mkfW+Q2ctnV%aCIHp5H&7&wo?o^t>z;3+Zr#`2G%`65Z$9Q2+eOM^lhRyc`)sX9hhLf;|$6*hbov_Ewv#1`<jz9)J4fWz4f_?_sV*oxq0o-ZBJ~;kU1e)vAie)QlSl4)})RKYQOG{nfsAa4@V(k3r2#N#^+1e<YDO}TT0A2s1f~+vUQ9-()&^ki+mKwxYAh~rlOhXlRm+D=xMMn==?<K7lmhGwfx5YW=&GTjN<#^OX=Y=YHd}b~Bs85%@YRV=oX)V=D!}L8JtTZX3gw2d0$Cj_5GrHK@T9PB$=IBUcX*!fmeI92lv8s`il}rnK$I`5^-0I|8c6*66X)p2OcU=&sFFodsVbvYfRzZ5R*TFplS&v%ZkLa`N)}ML<lf2BKFJhjx=V-id!L8m);i^ooij5yq@P9&jO~osQcQ<~*n(l~RVW{51hZm#4>0<B!=0LACl(?!53JP1NB}g2KWRDYx9w~O9T(GQ9Cc1SfQ6+t4pd;=Ce8#}~Cwx^QUPYpBtO|GYpYYX(ROrD3&!UiCwt${(?WqASS31N>Hfx@fi;+_ZqD!Ob#zzU?C-Q|_RcXDhdt(2o-?mb}<PV~Ipv_Ga;GCNACmDsQCixx|TpGG@0Gqx(VJH7G6X4&YGGH8c4DNitKK#U2Im)-7<y2p);z2C!Z@;+hN8bx~_Eo*~1z<ItYe1suX*V6Z^wgJLIH_MLsY1-Ni`j74R~|jSpi{f^c$nk!2)yt?${+Ep6})+z7{1@p69-@>3j_n=cXkoOa((?jb8C!`', '3e459a194bc09e2c55e0830b72fdf493595d3a0174ada2e53d6e032e252bb519'))
