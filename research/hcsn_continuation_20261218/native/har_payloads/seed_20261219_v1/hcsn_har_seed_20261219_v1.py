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
    raise SystemExit(run_payload('c-ri}33uE$k}mpJI6i0I%XFpE+!s}=&$wN#X}_t(*LK}mWL+MR1f^`}Hpxs|a*hA{iwG<PxTI3Hy64WEDR<iv2?7Bi5QqRGzWDtK+m$zqk3269)ivMe#oeAaPtLP2NW3(h>DOzv;!n<>+^}8Va9-uU>&Kq&W%);MzGu7n_2(y8c)zGwxrYiaspzL2+iv+T-|><!w)^>Cn#~%@9joOEsyXa8E4E*h@ZEm5KziKS6G<Rn*PC6*SA4zCn{u;7s@_6f&hD^Y^PN*d<=4D%w!6h<2Y>S|+d*BMwZpF2V%_YW{S9{-C<Whyse9J&a<i@+QT+_Q=j8`@#r96c%Ow>nHivb^kdp7A#?8k?g$=Q-6T7Y>zHgvg<z~6$CAQTWP0tO}D2bsH72C50UR0Y;>*a=3PtNzd1D`#q7fUSo`;-6m+w-4Z{rKv|^LMX){Uv|<>u+yfyv%=o{>!T$U%q`O#t%x#dQ(5dR@ZwN3>b#r->)6#{gVc|uww6@oWsvIWwV|`U+4dRV9Q0lC}}9pn#}>maQ@MI|74~<T0kXOBImcfJWwy#KCgG2f96<O&6W+9r5EdpZ#n!0ld$6-7yMJ+tl74?*}$aSFh7b#^GTXzg&!4R8I%E!+$c_iq^wxzW?m3`6-!uH#HkzbvW%n1O=^}Dei0=RE7K^hG<h^WSm!1F?l`}TfAH0o?QcYDt4+n1^X;AdO1!3_!uOFE#l~}!%rpqoIxD#6mvvqGS(X7$GS^G$EMZkuv#5@JpS!gil|>dtu~)L%55g#7VVW}c{S#5|m)Q~O*qSZxfT>3b^inS!Au!6avgCCcb2m&<R+kA2>a2tTbmO=VcvZ0=2us)XeZQ^(KTLp5KdMs3;>hLUNd#IfGD>Bdh2aR5Rq00|XRZsR`YB5@UL|2&lv&_=Zt3wjEz=~3qdE=CqAII8i+o-dK8vc#D~sacROYZ6_ZwJuC_r#=4AbmKX)-plVHj3*So<-n<GAvJ6b9H0J?uvmyJ5hKjPo$|lF;?ytmbaTtC&Sa%>vIWxuzNaxq82be?bz67GO!bS(Maal4XIL#7P;lBFs1|VVW2Zih%Jbs)L{`3m~9!t1PNuie1J^o+L56e)47Z<lXbP|8$=u@PjBiRTO{(`tUyz;D02*e^m(p8~uK<;(57Qt&WfxXOTNXX6bVnmnce0T=Qw<dPNwdRhqh9R(mjXb&z>(9Kz$m_X_9)P|1N$3+@IfKaI@&4%ChOI7g;o9E{M&Yg{TY+dKpjR01!S5iFphs8YZ3s>}<4R^WiF4t$=#NWy@-P#@@1QQ-0Dw4q#pnle6uur5ca1DO{4ZctSP=pZS~Ukbw$!Xhc^u=Eqo;O{hvf;5RM78j{o!;r^G9k?t>fjv*1Xwc}!2haD%R!a(#S3rw(5OKdu!yp7%&5|Gl!NNe&!c0ayg&~VT0*6_~n44s29lAwXaiH?_<@|Yk_>wdoqc4HATlp}NE-OLQ6_Hzk1oBt{T>_z()r@6j>PCg<6@KRXaS-x~@jA{Duk_;6=sRt1Ou}qzHS;J9d|1L!l0`vK6lDS18PHJy&9I)cxJ=wQ3sRSRQ3&g)2$BK>5@Q_x09XE(-p`NGe7}-D#<62V{jGY!Nn}go<C!pucz!4sIVuFB+YwCb7zgtbcsGfoqGYhJ<0LMFIL@+^1!0`P8cRYy3qV{JY39SQ^9lq2Y*o-Z&#nCOVFWja;xAxW<;`}v*dOBykj|sLTt&DSaS#kaQ3oZgEqK5~&ktgdnykXjv<T85s8TO1K;%RBSy%z}Ahg^E(W|Vy6<aTA-W($t#CVvE&<t~5M6jV&KynDGNDQ(e1=-IFSa)8Txg7RUSeK|@c?^aX79<NZmIg5^gRs6wH-$Nik_5KtC<Yw?R;~*jhPi}&8n$E*-LOM@FhsRqgX{!(lqB#=Rk~FG8+qZPZfdABhBiuijG>Lbr$4V+mC^a}bsRci$gd7d*5D6hmG5Azc8hWkCU*_`=^5Daumdce?Pd$*NGTCjy<fjyFIL;lZttvc^xI$8ht>AZfjZY)eEM$Yym|Td<vZuXap%zt{_+xh{vODv9sZFm4{XmTct)_|d%kO?=VHvZ@WpyNXARr!*qu>e=2ZK;Ex&-5HCXWbIGl<v7PYgTudBt%`MV3pcku9G4r9ILm);dV3h~i;v&U)|O}$tzu;J;PEteD3D*gv*L&Kf_4V3YhyWM6tLERS%JHI%^9aPiO0t5E%hsBPAmfRA7RIh<z=MT{5DK#peT%OMy|H}CTj>0`HZa2+hzxc?_#@M=o2J0Ow_nY0F^G6&~uTKJwDTiVD3oAFpf~^}E$;+!5{9nAs$-bRA&Ek5+W=4fG=L6ernX_0sTZ6dI@cFIt%$d*!&QqH3dGqhP{p8(r+Lqh1#S)6rTfVEy$!GYeE$f?Q*T8tJEq%M4oPCCx@e6-yf2JDTE{yLhB<jqkPo7fC#$awfVTVOuo&xDlv9}Y?Iitd#r}7KuJ4aO@$U)|G>94D{HW);~h@bgx(@ZAe%n8k&!23)03W^Y=x>2Zx{zt8MihESN`aC+OGv};Q!y#u0Ycs0BDg1yFwPWjRK8a0cqVYM1BR5zpi)PQ(C5I;8!3cbSYRwtHg;Bs~v_|bZfRj}<#L1l|@IMqVi}iuqZ*XpOvx9w9^_m0u7;GVE0_)^dJ`{^@&rOOIJD8;Ffq44V@#aythRvr-Sk~WNh{pRb1A2)K+3%1W#D^1N=6=INV>atgg#6Fu=azfUXxgE9n~M|)g1iY0#8X@;&)U&A8=T7SxEv!&RV!xl%<-n0u+eWc!RChnen>N~o3;BR1m7G_yw}wP2HswHLKv#o@Ib!a@%>@9Ha8nl5!7xx(-lnZP5fKW1@tCPhK#X?ll9Wu!++duKJ&FB6|%E(d1zp7aHxi6(KwshY1l{Dzd^^W7IYTgd=CuakR7Zx+`)~U?XF?7X}ErH!<w7rqR_vS61A>(o0Wqq7rb)ho7YEmfS+H!`}40qyhW)ePQgGE1MTXXFAw4;us_5PV6v|p)JphHJRtj+b~dFltXR3*<h3_}k*N<2a)Fdgpx10xi!}qu=HOD4ujkESH8}&W`>y-Umka>p@}2yQmf?0@E!g!2#<Xo^=CIpE<6WHj;wS$C>NGc8u}xG9yquWmDrY8HGiP(yU#QI_UoJk_B}uO#rRK<b`gFs0{KD+)AN4AbtSlG8inH~Es8oX|8EvAiJe<cFY$wZ#G%Fx)d)R9gOqPP4;ndIZzNE3go$olS@;$%ZPo{<%CW~BxI=yH611Q?0fq^1L><ilUadk^Dxn^ojNKe<%#2~K%oswneVtEeHN~;Tqo!{`=YH<w;??l$6j0GwTb=e=I!3G=4GploShO4a%=w+v-VXCZ#PNmA8gn=roNk9bw$OSDClmu1yQXk@88RHN0)uC@P(sQctQrTNq({a*qvQ=qiP+gsO_ua917sKkT77c8F<&B=~zibLzWxs!E`zSaUJ1KeCXav^yiopn212>UhJVR4Y6p+T@bYK|e_)KKUK0lY6)piNm`THlzxM+)t-sB6kw-)=moYi|2Yghf14WG83>A}|nhfP_GeoqY@wzMm<dDH%m<I1|i(Zr#i-albrI)UA|<D9gF#kz$4<5e)t)C#sHr{GR~ST64zHB!!DjpM(+G1j%7VKvK_J)%fw7IQaKB+HMmL}RSiOL_FWSYN}3vWi9zJj`dq_Y>+N4ha52CGN4vU=Q7V1W^rL#=fxK0@%jEqwuAJ5A|iWYFrZ5vWTSDK5)Znpv~iVurOC(99(vf<l5;&j>l4JhUP-hPo`gV*Oq)e8ESyK>K*SP_M$U=2Pi|=^<abAggeruKzB>3B%PVSlNd1zdtya-khCx+gp}sSva+xjQfmM$41W_dB!8AI!LKp=Z)%(fEY`+(fLM47w1q2<CSTVQ21^L`QehqavRU(1uKZ;tMgj(!%N?5cxunC7C~1g!p`5YGcf2_)se`|xF(5C=P#}`6ip}A_i?y*7sYourgrZ+8d4w!0-)R<B!*&0ng=MPN;)?HYHlQoAHMbWb614*T7pL7CgRy3Kx!G0FMM>5retFe1C`GaR#HcPsEYqs2O%9*!_CiQ?*!f6*WhbjeMFLuPp5KBM43Y^Z9!3xyM{x1tR@*jd4GJk7LO0O62#pYKCPb^DbkEn@&+7b7t8NSU7`PO-qKQzwV9jkl<=aL1VaYFk#QWVTD$dgDXP|=(j16-1k`<g7S{B7YrB^UGGvlEsH@NM{bu@z+2C8|dGP%e))op4J01LLvKfy;px%_mnemNSvvMM&lsP`4^wbTo7a)+}#8I&eK9v<)t*@2JzD-;F8TJylUpJ+uM{uu?x*vmPJx{0QLCPy9Kg4udI@uv4SWY#0cNSKr2#0JHfn3?I3x^P{?H;47&-w#}gy=l8^DLFVjaUrlJ*;bV_5sBBW>6i|zSS2E1zeX83)RZAcWv^yE=IU3CBZb4?87($*iYW;o{0XJc=f!rS+n60`;?#lIGBhHj^lO}IL$ut$pvX<5WJ@tRa+Tr9Yr7yiT|rWT8u4Yl5bCJ0Yp7WoTFgr9T&U`uiwmQsp(8hB_)Cz@xJ6xwU9&)u4$mhsSg(TQOI7t1*u9#O+ov;7uh+nZ*ZZ4`AV%Gn7ThH6uOe*%I~Qj2S7bzY&y#4O#36P_E|~`R=1K3gUVm`2sO1RAPtVj(b6RUN=L6^4YO!iA-t7*&OB^yC)r?J$#Y+PA8vnr)L|OlosD*`#)r&`$!^=^L)~oKqtUcY-z#&ARzbDo{Cd8I5FSoGvL}I^LE?TQ^Kp3#1nbdfSJy5Np2dy&akB-OBJpX7#bh0-@AE;kVj;7lNFD2XB##h$!9qekbloq90UP8L8&~>zI&@y1xXd=+=*E^i*3mvVtsiV5zl@)MKO4-cOD%3gczca_&RSfT^?rFeLbNfq&4yiIegot(;&VgITk8tEwV`s3>osw!{WqH`KlAdVJ2BV_n2D^dIVV`ClJA#$%@g>_fyvn7+EY`1Cp!e>I4(51ujW(-MP(8Z3x4C+;1C<C=sYN9$5wsMW8_=ALrsvnNk=;{PPffGsWov*~c7{4D(kjJ{Z#lBjhVH+tFE7;&pv@6^jG7ml&Ax%5-h%4AU1D)Vwb_A5N8%P_MzvYZD_%3ub#r(=>DJ#?B<)w#1BS{c>dEVCG*&o_WixSmc1^SR%r7QJA37zJxcS5v*Eh;|0`0i`Fu6201TZX2NpII-nI1%#A`{8aO}mUQ*2rY<pX{31>Mso|&i=St{e=~HN-JrY$<4v60_AZ-moZXa8Wm5C^GVVcHw$@jqh%`=Bj)y}-O{ZIE{wX?bUS9YTzcog*Vf%DPQvaZ-8w-(K?6a9o=;lx@zU140&!_STA>~3&Rw4_wX-C`EtM3C3p~(XbGEZYn?bN4QmREQ^_td4^bF?f(42uS^j#}ipxIoFOm2TAWCRW0B@rrqTwUES5h~u4J22ugz#xnAE#H;sPpZZQYga$(4eE<NYeq{Ct=bVcS9M3B*Me|%bq0>O&h7K99^K<-TIcqG*1(s;hbbVm@t_Y(f!*+V$#jSa44D8EA2_(#3t!lQZDBynw#NeEfM-D39-k`1I|b!dE0?=9pDLb*M~7lIa@oic`cL`FJhK@6k922w&_c&6S0lsTs1a^vj%l2pYrUMViwvoKZf*eswbCV3{t@IasblB3{B!ktp7&NA7C{wbg64>nCo{3u^x7EY8e`?tCg1)_Yk}`_#X(Z#=;$-8LPYDaJ=Gc*DU8RF&WFOr>0T7VszphU$CEfuG&&&sU^^A(xb@<;cZB)9W5|h_u-n$o27X<^HdURGZNG<B4m*wt<`M&d&cuadxnzsg`zMkY#QoBI^`TnqCgNT}X!SFP-@*vyn-B63MBdE7rUnY*XLL1&5out}Ohg@Y=F;x6WI)O@7i}2kT0?3s#Ab42QOJSex!le!^tPtnR3!X?6E51FK+<Uvr8E(Jt?&sHWG?O%=pv#5#%tvH9oeoh3KzaQ3R<(ZItTg=YJ2~_J%f_Bd*VxRsRw38PN89Wj+W#5Cpqxz0@znyvC)<8j!t02_3r%n?)reyTd(PjvN%M!IjbrdOi=)~`?It5jDF_ODeG%Gw^BE8rcE|h1v1f@7@<xrj5r)NOtB;4+lN#<Sm#g$>MJ^&7M0OISY0#G!%LUf7y6b|e>GQwfM)V$`H@eiv$oDTZ3}`H^Rc{4RTq^YC(QZ(eL%bj3NCwZNEh#j5na}Le)Xm0sA<Pj;ah#4(Np25gQe+!NM4owco?xxk$&mF393J5C^(v2SfS^pXQwz9qB^ah7Vh!TbtA9#ys|2?C@X7T6x{Xvlx0~FFt76JEDD()B!20$C<^1iEh?VGejSwYn7h3fxUuQLO7{w)$v@Pg^_4hB#CH@x*uGe?+r{dzBHz-v>AnwYoqBO*zgfdZWI6W-ZdKJ0N2k!tE6Sj9U6?xGb>qU#!op9v8}OtI!XU2G*oR(KQBubqPk5TL$|4kuETJmAfAYe5K?goYKo5BkWnp3n$td>JFITqvtvPSFS)4d=SyuaD9b{lT6=m&uS(dt>J4f(K!2%waQBhS<98|!VSr)Ro@T#oHlEe>_DnpO<K_A{Y%sS5g|4B0!1bzW4i+P^U(x47l418Cm9DZ`cAP6G#*)BsrN{XWLiBIFS@Z7>nGPkV4ub;Uji2M_0u321zgnQ6}3*3;`UJzEmUBG#DQnDg-6QJA=s<^DvG6`$9$SOC8tC0I%nHAiRY95tQmZrtXyaiDLa~nV2yan?xPCd_agVc9Z*G)%e5y}N#0;?(vGZZ9#a%55&u&AGU5d*6$fL_9~b3I;i5Su}fgr!?1fyaEmD3d4%($M2kT5?u-MGzD`W{<WUJtN-6akBd-_yH?32&0gDMU+NqT!TRIJkI?p%z^|~YFK7v<|c_(vAC>!H;c2Zs#y#RmS^xNW+NgMh9gN`?-6G>nkQlG#vX=>d2To|zY$pEVc>%ZNnx@1S#V6+dQb+o5<hXHI`Ctj)u9(xysEuADl-lesVYG}Rgn+7Ax5Zy_|0IkBHO1)^=NDM<mr{_?E}`YTl%m+W<})l)C-cBm9T|ooWTlCSyaYl7S?eDy@j<5k6=lIKn()dt-UZPd^Qs90qb{cY8UB)r`8Y0q^^Hd=)$67z?{5Hyf|S2V`&}2I!)s=OKRZFq^K*{^t~#mS<2vPSVwM|MN#Y*LB)b^Tc7t&(*ssvoNyk8KF@-}O<2w2*yRxmk~FFcFRW`=aS?NC(ALU0<}QfXfQ4D?xn-P0pdF0F-KMGci1QS<WAk);bBtpUx6BXSz)uU%ZD8<R5R+j7Q{#EislqK{4E&8@=_V}pd^ZlGzyr;vin1vAwuLr2Pj~rdx42$_#C*_-N<CiqbsU!ku9Ae;N$C1sRfZAtt}2=D1*H!I@53~?VS>?^E~wQ}>DI96`+t)a6@T4CrLa`e4ED1$&gvK@DJeiPtNk*7y}@&V4I__NJ_9?#2M$ca6vN_@s-iyn)n92rnG^MZH3gD72F3ywihY-5po3L4ES$;(69FU4c>zjG=4Vv~x`3ZWegFzw0o+$*F6gP=-(*dF<xBz1=vxjOnCr4IDZmz}cnXiIDBuj_URal&3zl5rGT^}2PwTpXouGEhG7b{=uePKfu##d}L!c``2VkwkKPiX+#tY_`j8$0`g&@1#z(Y9z$|P72W#ks6M?rQ`)Dho*t(6pw&5wI@et>+~lz3gbu=Da71IH7$P6PNA47C6@+QR1yBzge*R#YV*F+vdk73h$06?pYuZ6!Tu0hLL@7%zc*5Z|sBg+2@72vv&E2hGXnu<v?2ts>4~Uj;iArV!MK%uSQ9O5(rC0{Y4cDzZ3AfzBH2HJGR}s7scDNbrh^!*3aMDfVJ8$IB{;!qf$$yvY2zW-wJe3A4vtK={uWiMOFKK<v{J=vZ^ZtNgHD+?q%9U_d6YTSi_o$1VjL$m0Ez>+K=O!$mw8uWTF<eGo1KUgyC)(v-h{vc22i2m-)Bn0x-*i;cJ9OgMkssN}YG;p;cn(J%|=L4>wNqCZi`)_9R6Je~Tz{frSUM5{NKpd4z%x2*iYuDLbdnq5Qa0rV$p&p#GR$*wYtJJ-H(A3b>zt@~n%1Q2Eg>^xvQrbSeTZUPo`oE2`BBta5@Wl<y%7?CUl&I6I*0Yk!~VnOA5492lT^Nw$Ko02yTxjP$_<Jsy*^g9>sEPC(kEP78+_0P|L`lnaF{G-LSzV#~q?e*Jt&tJWHYn2J?GC%zK&%X?m3Pq{6uim}uHWJBK@1FniL-(B=v7es*E4}GTF&Ukl>t%Ooh?z}wm$S0WZ*A$L9^VZ={@j0jeYe{T)k4qjMxNXC>^FPhias^%^ShDf+J*G0ckU*}=2yvcc;MskHOw&Qc<-Z1;iUmA3cLvtKx}+@_r0^`AIVK^&v(E;=zhf-ssV9boMz9rjlsQi!Hmm_uggs(`3$CIvEMKG8DCcmwsu~<eECvbMF;*&M221;HiyP};mG;X^(mKBtmF>;3T42D^oPJZqo#4_795>(zjs>2Pj*LtLPepM-h6IKCJ_L+_$=-x>&3n=2k`Wq6-%z;GbA6Pq?QilGxGcE?~30$|Mu#&qpqYjJ4ap`0?q8s!Be7g??_?dNCBeT-EBT~r;f%4eWDt^`^YN_*K2MLb-hGNcAG8wuU7|gwMn697zeQ09`@2lxqI*<>Zki1M+qg2PgtzTukm(|(=FZcV6GTq@@<@@HJ@@Szjw&1#8F5982aYGpzr&w=J;-KF?O7WZC*ztA#uTGJ(msk`QHd3$g4&37rcP&s0Pv-8>mrZ+Ap9Y4I9NCmu(Y<AChpGq+4zr7{U8iO=e*;y5ZbeAC^l~R`<LlVB<JLPYE?XXLzk*L4pyNTVlQ1Eadj(&ixP!<!3LV@NM`{#(XRgwI`Pz*Bx=+UUs;kN(Y{KfY#z@{PyCN^XKPpoFBwB&;0XZ+tp`UkPJ7Bco;-@pyGRB5u{!i)v&WM*G)hHz@yW!cD=%P16UcM8+nmmu`;Q^qy*cmFV}(3`MTjf?Nk6^g3N+R)2k(4tToL!(44<{`TU2UU(WZpdy8bY-|rTMR;b=TdBg8`bN1_QzxX_Jp0BSDi#?k;|9G?5%$#4>e7_OP|23|EX98+(Fr7PpKCEDEJeOOm^9IzC>or}XJHO!$?7Urp*0Keqi8pfxhw*0yWUsmN6K6ZRQh&n<+hMc2n_C3RUgwA1QnJW?zirN+Ju7!0%c182ZmXGZcGu5j;pSO!_bi;d&uleREw}Qp!z=cDE43O>OJ!Zo3sIT#yd4$?Dso=op0H-pEnxEEh4ZI>#TV25H0fp(mZnX%oUi$!Y>?6CAi<tt*vF!LwmlTkfoFc`KD)sI{d@mUN?U;+ckQ6UZwDM!__r|z)?`P6j<%b}Xi!&}U)#Fb@?n3%Li1cVN)z9-PWY;TEu&)){BAlYm=y%ZF?Z`yBHSVJqs4Y*AeA_uyDqHG$Y7NF7CpKZG-e3Pm)Qx#cE!pOf=7xPM3+&@Q?Gmg(Zm`C$=bpiL!xuR7I6bN^;lGbWdUX$4~sNNT$g33=Ylw^qM*vEG~{^WkZ?D1xmQ<332y_hzbt5HLG7Z$5G4o#p5OF!5i<7n>{@LZw&4qW-IEA^qow7@CUX_7g#b^cF^zfv0_<U|LN!1>x?;daj7Hqwx(nS|IW*+Iqt~4=F&!3qW^N$oCZmt9$qv*N<2(xLFiQQX4#F%3=7K*37;#yaz_ytBF`-?;2ACm)U*Kmh7|gr^)(cqLGVqt#IGG*$?l`>$j$jW-Fy=A(dn7Js6F`|)yMBsyKJastvBHgGFAS5a^y0{Ovmh<1I!H2Jc}1O8+&zt2Wse*u(~FWc8l@E0Vwk2`nns0Jrg7@xkyPYzm&YywoFYnITvj!h&^)XC8a-Pg7L+j<)&;EYhfxZOMZGyruAjQuD76S~mQ-F1`cZ}64QYtzcdnoDI$>VK+@$o2Ai;Z9mw7&@L?BM;C`-H|z-!pks6|Eh*(=cZ_Ne2(6`J_7*7~J`*n4={4ZR>5XOPlOc#(3RmPyQ6T~=9Ggg#!fr@%BI4Ba}+qPR%n49}L`DuVh-(D{NiNy3^vN=NP<p(8G@U@K0F(5vG#aSJbIF|Z7;5!$T^{i2Mb5ZDIRcHlu@pi6b=hgB5>saw0nqjco+BXorM1)lIFUVsh<MO7dYu3yxF>oJ~2Vd<e0R}A7OE6W7R`lVl0Uf^-W)~mjqwZxgoBlM&$!rD)2FW|7frfw9$(AVg97WptGX;JW$7bU{0)>)WD@VAc;utiV>bqp)$aeDF?%vFITf-whCS^#^6Q4x7H$e+5bVO0l=c|2nQ`qOzSdR6#{yAN`-2x0A%pn^P3PacE2G7v{;2|HK_LtWKn?8POo!D7qOB;-D4QI;_dV$Ju;%8L<2y7XB98=hO%EaKnN6XT@p5qiQ|;*~*=l_`2SdPV6~Wn3q?OrntSBH^*e<G}L;+#)X+XKCQqbp@SsgX(d5@)+C|_;KdLOaQ;Qun}|DcZ=GE?K$w`qKXUjGz+REfz3O>IRooEbiv*ZGPj89IC-3&JO+2gu+vqwSApR5>w*U%-i^Bnx|eZ~QOvKSlmR#SD84|b6+z6>(hbV2U>SGA2lV7$P9PUFu_%RQJH8q+H$c6IRaN9xUV@-qDX2p!3*#uQk~Cyd0`$i*FACVwD_&%HjmIM&o&C}W&};hj9H%<Tf^qdT4vG|kMeC5kUJ!Vt3oMet78jrjl9sT(GZ0OPqz)QWTvfj3M-i-yAo3#E>>oh!DXbl(**LAB5r<_F1tpAT0mPJEfp@=E$Y8`1zkpFsS&E)Y87Ow3)dlEO=f=!UW019{ZpnBrbX-fq68Gt*ZsNu6IA^CYszn{~Aa+qvMRhs@g`*B(WmbNjcnSK3lyM5ZE#uOKE*4-GWL^c*He~+e^yThR`VuBd#G*825m+uIXwYs9)(LFUKt8A*5$t0uL3s*xL&y{KJFeo`1>M<8f-DRlr!Su$r7xKmMTrM?gI9y15x^c$`BmVekrqao3ra-+`vj{q4x1h@Ruxw@^tDJTpO<0%2t20LrN@{U9~7U|jlswP@n3OJv}<6r5+te{f~^ArA567`bJ!}P%FkfhU@Fm>3_Uk_{79X7BrfwqFGD0mP%k{#%0K|1M>sl%doipfkgRpWBd?0Vyog=TuYf7D5;S+Wj{Mktq|Q7Jn}G>h#(q`<Uu9le0EI;cLd)lITBosFf@KTFYwRbyOnD6!RaAo2oq`gW#Q_+#-_#jPZ+eWG@mNxG%nnjSJ{S>k>6f5iR5k2vpaw>ug){W+U|#6Q3CK5?mL&DvnpI%Dej}S%s?%f4446m(OWhLwgrF+nvQJnAlZDPKX%QA6x+3mHu&YNg2s~C~3=|Le9ki{edZf-g4x2@wGZj%5)G68#MUkT4Vd<5ibtPF{0!M)k3)_4JB0I`LP)Z7xf})<He--Fe59!RmoI){-og4en5e=&J{16X&%e2BcoFvIOFM*acjLI?q!3=B#dtl;4A@Ch20G=QCRfta6CD`K+q1f`dy+`wdx%bDFsF-^k71XSN^$C&)Hjx^AQNf-F(=r9!I&#swKMuGbcxjTLvpm?SRRQ}=z#c;MX<QyAM~)mru=oRDSTN5(Nb<yGFt$nR0YN2be=z%?I(xtY35;~?a}Jvzs81#AA2BeAImQF7NCf+DM{N!G_t9Ov4DN3|HQUR6t6$`H5@t5n(6N7*c-BMmFadMSdKik&?ULk50%nEvFcuG!q3KX}@m82cd&8{2rMjfM@*ArikBARCbb5h!n%GZMdK!oQ-UqHtzE6#T$g-bO|AW-)4@%(KZDr!1G9BuF=f2wX9yIDOn>LR-J=cm|Fn<ZmU(BEeYj~g+V-AW#?uifQFVFV}7|e5%pwD4h8utg&^E*!?5w?_seID~d_b8KD!5;TB8O>$b;T!SPvuX0gy!&>iyhuDv?WeKeyiN^?c-kqOiKjM4`(ov~c3EF?zs-=o;Qpk;(vhgaK05aWWm%`Jpe*T3qgX#_r>vki4EvKCgdLe8R#h7GC%3x*1zEm*D<P=rj6o_^n)k4kW)fzSV>W2^-sA|geb21Ox>WVdsx02IM1^P0hc%JDIU*LDS;JzjHA~`IOz4~Kz(gEzfo<;{O^C=|9+huR(_#iT_fzwjQO%T(r-#Y@T6{x5soLF2ZS@M*jrLH&z}g)4PQBQpN1emgcaC;N`U*()#ioPKE`QlH$AH@9FWV*CW4ro6bJysf(JxE?a@Z{qM@!!4>c^iKTk?X{zY}R=F!1l!zyA2+s~4}H|CGOe{*NyS4u0L<GN0nFq0|)k;;TG2-mj+y6~Ddt=~N>6SJU4{in^o*a$fxT`7gh`{0ZUlFSXaP>Al)@TOIaS?Ru;B+*C*WQ@h@&J-5`ZKPr3&YxVV;mp{Jx7w2L?sl|T%{QO_?=Wky8`PKh^ng8iu-@U}%!Di|_h27T=<v%Shy##2(saDub66~S_;YKBFkaSfCaw38E5YC%U3P9!h80-o^3o+>k7jCoVYs9xI-ajD(R^fVgZbRahH-|OlT_N0{C0i90JC{WXS#Dx<Z#r}E?C41^ISY|AKWr;RrlKlsfDc(<u$OGVSuM&O7rR7|B@AfQ#-8KS6IjI5E$koxgb4IILdHT|5yZbhJ5_^==r2d`N~jqVuB3q_o`2wX5|*)tR<dd42*-o4b-L~u5oL5oxsFZ9I|fl;wuDbf6RA2y?~a4USXdvld=ab?zavbRo`*hpZke7U+G|GuTJ=0vOrbIBdh;lWLF8C)+=P|Wd26tPIbDj{i7G!nS7x3Yw|zv+Y>VnS{7Rf{(~rU(Q&Ge&@%oNK*Vj!K+f|Q=;?>{#@HssXAywC0Jem!CV!1Wx58(H~(#khV7rcRm#&?Z`4t)6zUrz@=?Kvoo)bSIPJNsFe>sHo<hNOXR7mO4gw@P&E5&vjE0GRpd24s{JBIg$^F+Is~K8#Z&=KQ-0!U8k}NB2MAJW=+KPEQh_AHhKCL*;5Gb+xScZHbOb6=^$a`HBSXJt)sMH5d+v5G*~qhvkH9ZrYLJt&q11K!+{SL9V;<E6hb<zB>+r-+JXAD6x+0cD3ORt!7F|0rJ0bWVVX8e|}EKFt!Yr-_6=ZG?VnS!cXd&EzXddcNzKw{l$ek$G_BuC4r_cdN@NlNXOGbw)*nYqEtAx%IqatMz`bEHZJ5Kv}7V5>ERaj$b%~S+T3@g`Z)i$#r8+UTvStvYlyzIU>eb<om^5;Q6kxhJF<d$6apQ86G&_%eBrk_Usnyb22(5K{q)Mh(l;yqJ5<4jT}toGUQ)w{Yt?aQO`C`29;zNJe50{1)@l(0wOD_I@!QaLaA~*qd+YRy86f63a0(n!pAqUeIpT+QCE~CbE`6h3i0@1%T<8`hrkKBY^Wxl1Z@*|PH&ZWCNh!oEpyON@%-9}uQ4VAR7M&QQa_L@8+a8=Cz6MtCE39r<UQwleStSUdA%T$>#F0$yP$pNWgrXGAq((v-0d8eHAe%22K)2@eLGE8{=6^y8Ui~^T=$Q^HqcYQn)I3|ZCv13;FJnLO_Jr&ZKgc*Eu0pKTKx*e%Qr}vX<XXO&?D&#m3%ZTa61{Mw#qgb@%5`9$ffEp@SJ13j1HbJfYm;Z@L%3w5uWx0dA)@~zPElD8Iq6=e;y*yC%_t%zhEOl{>Z6TZ)Hj`3XZq4kQ7^xA^KH;BBj1`6g2d2x%UOB<#Pnx2C^Rt(hhk?GaG}7;7S(n#gec*A*+wPGxEm86to5Uv^}|xdi>`ESX`8gfX+YemO`7becw_8Qc0)Aq9gZV><T<U<$rKkjWn|G0ysN&XlW@sHgE!bSE31^K8Nq=YQ#O9FM^&5@iD8xJ;4^*W(j6%s=Xs$Li$JrJKKC2aMUEFrc53R&vwz9uPm<<oKgX_J<5a==OAMzD<980{zlpZHG1??dK!>o-3T$%{eLV&0?DiYzkim>ie_xj<r;4;bA;TKAL0<31`FGjc7n|aKMMLv^&&;+5AtD?UxKy2A*#$dGM}~;1oX%}{ut=_{!OPV^i5!cVV$m4p0ebLq1-ERQ;pQm4d%K1fQEh4&{CtLi&y)g264`r?xLi(lVr~&b36u>|w62;Y(FT|TpeZ+FNmmrxb}5<mlfra*-X@3XNTU;}e=AR`H!2F7ErDRv>YbXwhTGo_CGzh02|?Wk2upsX?M*zI4VKqihw;H6->8Dq;d<`O3c5n+%<;y)(nZHVAO5r>DlB;F<3|dXs(4AiUG=vt`$my?VyHkj4!N5`sF`ZS>Z9Ke-c4Fm?{^d2Ms;c;!iz`tq)+qpW{nx$CaoOSiEhTy9?=dcxp1)_qP_p!m%&~<;J&!qCn_}7ncnVpAu`4s>k$>e{&be*{eAhO&nFiM1rFj!#I}<`aY<_a0P9?KnBZ!9f@;wwNYt%4|4-W-eBVC*kM_9~I3kmdH**4SdQU3FcjiTzq)D8vpz5vVr;6^!>M^l#;P#U+4dE)oR-yud^?|P#q>p?jkN9Rfe79A(+f$EGoN&_@#v1o8uu;{^Lvv%}RtpS>3&&6wN6})eZ*qC&OXv9X#5&3sPsUG(1!%>ImS?9)92&%E&<Ga@(XGFE^*aCI<&Qr-fA{i-w#1Tu<jaeA`1Dg*3Nt|!LH%#=d}|{24m>@;Y&_?KDZ<RGZS;Xm+IGr@1|s>F&H7AytqfYcLqZ~cN20zAZ)jtRiXg!Lpg3SQ4*0@Q-nxnH1&;kh6qN%pnEbE%9a18`LYtT_VY-z|%h{OKSITr2%(33mJsxh*Ii4k6OuQ_0L9e0zx#EA*fm+*hAymQ4HViHp_za941QA%~2)clG6r0#}oj?4+@#4-6gK;n{_L6#oY4Yw`)}p3QWWRxl)N--4zSo0kH3U8vZHn}v(7nhg*T`hz1^o*8>TYn?>0p4F$8+NIHT^#L?JxkFJP8nA?>EBerDiUujp^_vZX=z^O5oveX#+4#<dYH2!DGxUWkao51=#Imgn$;c?VX9*W^HT6;eSsG$p`&B*p{QzLqS#acZ0qqc9AaniZRPw%n8f2VK#=2Vco)Y>pX(&(uEahkLr7b^&u%t1{61o*mpdQ*z5D&2W^4|*R%okofGUYJ<0}9Y3@awaXLq3=E3L*<n`F!{Ju|N7bCzvzv~qrf~gtgk;jE$8NTRzB=8tp8hr!cj#bhB-OxLIz59zL2F4)v`Ucrw0n^K1=Kln2uU_jtjIRM~uO6tEiRN|HtGS2brw){QCI8mQccve~Ul*~?SSv?R8$0iM-yXp<Gt`11XuKaSI2u)S9N7#L0Us?sgqk*>1q=hV4Hg`OeH$$NxQK;@DELnS4eX1g5hK(p)27<76k%JmnTV$v(bP0Atu0u+=;#l_8?m|ln!b5Lsk8etgmr7GcpaSCwmS4@o#Z(^$a{LI31F+7UFYJFO7u1%<yJ%Bc5=XVt5e{y`0xDRetPw%{LOE_ynFTY%lv=8eDn6zufO!!b_B&%KA#<f^fjD6diC}&eZ>+U1;OpEa5etw>e_HCG|nmp(>$R>R}W4*g)#JNo9R?Fm&VhpBZn_N9nz>kY3q3Q)hTzZN?XYj*&i#VZ`v=XgNHowDppa_y7yorHhoNSZyGk8VsEp)$iZkRfuE0OKO@(hGj#j;`qXS<uD`JobzpZ!Ho%!$rw_@!)^~+EHNTx0Wji3?TT!UZfB?1ckf80RIrH5h9msMvYLlvLjG{6V=u>Z)yMuz2eoK!0O3R^Ttxv{Z{m_8oQi{#>d#BxcodYTtcusv*0R5Fi8ZYfL3+L~h2uCsezD@8*#X*oboBa*&=WuhNPit)pH*DaJ73nmGHEM6yyqXX61gmb<n4I!K<|27vV`JbMLTflsM%~n?*b^0Yq9RUIe2ET%(E%_z_(jLM=r|W0<D%nRbU2F+Wzk_QI)p_;tXxUD$5kXrxo%b0sQTb%W<{h24OgM4Q(aQ@>-akzd#B^>bj+QOw-d2;sx@c`c)JtPDW{+lbtlw%f#i|J{t(QlycGamEW4>4(lq7FXC7v;$ykz>QRY>CT{6FLGhP&Flw^KTBr&FXa5J~|N?3qZR(Ta;k&Uj8Oq~-`3$7XqopVKypWBIXBN)6+Y^g86RNQ{VnCFHA!IcPlHV_Z!g<&^*b^soDd|<sGb00RaUQyL)5c4!-alz}X%$S?7r1D%ps$+aulx_-tilmBtuPA+%!k7gyb3NC~s;?hdzZ>ByVyXRsILl6SZy<6!Mg3v*JCU%Fco-auNnWhc>6KJlF(g*fvuAdWJL?-d*hTF~o2;#z(aYRgoMS-qgD~@hAoC}M?DU`B4L%(Y-swNR8+<Bnn^gZSo6r&pq+sfEn;(V8a{*S>&5G?lIJ*NXTHlK>hb?Ss=smY__BUW6YlY6pm_Q;9B#)?0Z$g{(@(vR_IAZf?(-xaxyX=-X9b9qTw{#_XJ<aR_7<MF#dpeJ3`iSDl3i^PegYFGl?7CvRDzEs*g)tP{&GxVqJFY6?=pxRfsy6k7aaxBJRXG@&8{!|2pK0*~uh>V9mN?o86lm7$7bW`5fikep@i@F@GTAlKHjuI+f9wPkod`=FRZ*3MHIKsr>JG}N@DSfJ^!y+W;~0c@=~YFL1_&@17FFVVUc|x*)T_W{E-F;C|J(7Dkr&1NaLS)h2Av^Kh{F=RvE4P|>XKp5#D2FRCLt}S+AV5SNY?xlXeVUvgNBK^<GUN)aFNUx#?xtM3>2OncWO{x#BZA#>iu-HSptvnHQMHam*x&safgN9uhr%BYV#48?TkD_DNq4qCFX{P$zOw_b$5mn$elIcf7<LmARXP9&J~4VwsDpluu^2OCjG2JHP>tN>3qGOvptRz@|P^~_J`Mh0tNsraOO1CmgOJ#4w)Ff{PVAGUj5szzu@KDJbJ%=^YZP>clpoH-~8h%@ytu!uYdaWpI^Sg2uOGCMl*aU{-(b`rT*>pYw;d)P{Fel{|catj|b6fyoJku{`ChDyEqZ5t}yYg`SKusS}tm`1YSRX^Ze(R?_R#iU;GLt^IPEuE55+p*7uUI{nC6wHRuOpXAS!7O9*JsO}x<mV#Zo5Rtr1`Z!jbR42nG(bmwXb;-5Fdkh?5FYRsG$p0istAKH*K5mAHg7rT`>*n^3_!i!|`7shGFIGEeH^2WuWB05tAnT1zjs6B(!yk4v^6r>iJ$<flPcd)!S$V?wVh_Wl<JEvLPQd`nTq}+U@^zEv!^GBLSI&Hey>=vJaEoidm&Z{+@6mq9J>?Fe<a3whMMow5<c<BZ_kH^%YL2P#DcmdzhsscKj4`f*g^TDbM7Y{B6Se&aZs{Y0pY7dfjki|vn<(YSdo+9CK&yb}WGiP;xpHMWQ9dbKEhp`nK7%gpQ9w{R%PespRUBL35oO$xY&+z&dU5)8;=P9kwdGqhP{Y0)JbvF*QphJdOkPWZ}OzE8O>T>cKzHdMC)dyl@)t>+>P0nD7ppDN^@_-iabZUR9+TSjwD*ADWHHeNpb#C>C^7sLml-8(oW>xxBQ2U*OHGYQw3tGfSA2dl!xb4Ks&C(brd7O#6T4}$aCn_{c@&(kWWX_o}1DEspd`9QRS3tuDc_bj%^P>Iuk1CF_VKvW<It7)Vz&7Q=r4cETuV?Zt-uUFp#Roo7Z>BnK3^(Tzo4PeA`OdKfq9&|?!KSz?{h?wDyB`*nV&YVj!dHwI?l7y!HU{}+M=l!j+leOPX`g>YE$w^{$;DyXkMUaXziwBzn@_MCL{qD`BhzGz1p1fEo5QMIblB68@7h5a_)N%XIjrO|JQ4C*2x}>$v5M);q0jJ-xSx5qTL80z60m!_MQ)KR;IQ9Z?^reeQ7Q!XuJC8n>_9wz!hiQSpnjmx6!C=|>cuOkPm5}Q0~!kl{Y*6hDlEvfYaqmcb--%>L0}2MTDsX(l1(vuT{JN%_aMkVZkBj@n$wL^u3I&Io}k=ZD2|&Q7;ohV`g-g`Gd_eyaI7S4E9f3NRzQe_={>#C1W|Wngd&de0)tu3%_x+*27_QW#RzEGB@CB9HLU4T-Kj_~4BCoF1d8hBtZ49LA81D{+~9#9K?QuFwaN)-RX=a4!%_z=A@O;R`(&O^z#OSz3xVCjB)K_&!7!Q5b+M@xmxaY?e}sL@P?7GBygIButT&(Vc9!i8&DU~JLyG3q!UZ+dd9&SZ{vuA_(1C3||7o%2Y&Q|e3)##`({5ds=_fy8cYOB?JfEbX@$qeQ0p?27{Sd=iHWZ24wu9wk%^Jkj@-kKqrL@W|J{Haq7)@pOV4~ddaXf$_Cf?K@Xk#oc9IZ>*!@S&FFX-f1HZw;q26Y4^$_&r_oN(Ix;M2^xSzKe_tN3^hmW5=<32Ds0SN%7nD|hN@w@j++6Kp#Zs`?Cnn`-VwA-!2t6H#k7!hwB4^<_|f9SsGV;8#!aTa(6#r+ogjUNbdDx2=sY`@<_0^U)@?m7?q_*zfS0i5&SE9uVv{w+q;DFq&fx;?iPmzU%=IND%~lgYvp<1yxkJ<ICEov+-B`Ag&zOrciv+AwN>tF6q-5jHCMfJH<x*Pl!VJptHx!@l@na$x@6tAk%5Q!L}sT2)Y(*ayOIdNQ*co@`vxl52F(#i#>DFo>=Wmf;O_kTFr8g8ePn0eNsSB;dv_u<VTiJev4ogpy<47jkpse^QkiVm}CT*n8m%a^2$V%e67}-)ED?_yT7BQL}5X(DV3l&wlBw0kg2PK5!+W6U~Bu`2IZ-RXwMjgm*P1I<W3-11{!;ScH}CrIj`i*T=*!0(Y*-KJuvgF(6wn!FSK3W@n1$ngS=ksn!SVxK=S1Sd9A!e5^{R}kPQK;j335Abj)KMW=z^cj``2e-~G9}Ud7l|YX6W!IT_hZ5T?eOl<9Him9@`ToXHKSz1{u5#hum!g(UO^romPnQP*&&NJILf1dRCei?_d^Ln4^b!i@wJSVtZZsEru7nJS!j%xY7)=pLyYx2%<RF`!roI1^%S;Js?In!_x8$am}Oi7@q=i_0quwuZ{C*!qBx6+q^MI^PzcPQ#RRv@O!4bT@4Mh~)pEB<PqLXb<Q;aK1jQU<O2Vi++k#%i~79S!x?eW25}tMQ;c%k+7@d11b8}wk0Z)_n=)E5Grh+rKSPpe&U{A)^+J;S>}6`hrUKo;;Lp*9s53a5ud-v!YKAihWTBhh=pk?&Qd`g0IeTvKiH_H1K~3mmldMXbgrl|<<Kct)ObB@Rd^<@YRy~fEyG(73a+F}pFlrHObP4k+;sY|9!obQ<0Rk8k=F3;`Fbv$8S`>`u#-?49^4!wBZMoAl|z)5ANu!L6h+Yw0n<M2Iam*y<pHcvj&n|EmGdxk)693XG(x!Jn4eilisskCG;hC!Ek6u{(2p`N4uc?0LVo5(osUOSoGUjib9~2~!v4a_O##}+gE|Jp#Zl^oo*TrW>qTw=Jqu6lnLl?k1lA9-B#FW_NQ`TZN9-6#q%IolJ)aLja1Iq#?@waE!2eHW!FcXPaT=#EOGy$2UJ8SqoH$XS3AkYl>>GpdaTDK*qWJ$F2K2HZg9Q?JvFrO;Ft9p~_A7~e%sG+3`tm*Rzc>FKD)wKN0YP{sX@p4;L1;v_%fNp!2l{aWLJ;;?4^|0@vH#&f6+um^+c!u+(sc3eo9%O3%k2$`RIctxj4O01t-17)!|GtZ4%9~4v3smo#H-%CNc~PY!;IWOKEmXVcW%H~`|r~^y4C$}+BfSi`ft`pyzqXMJ`SZ!eiYI1@XhOgWXJ!=j{lJz{~cwA>3+D~ZT6dTv$VX}qA(1rI;{Pe)p1<;K^i8h8+svUZiJbXd697*#xOgs7iTqhD_+GcDry#ZUddaBbQ!}T<1?&A+$>7!Fv+sOP2!{sSrKNOmA>yY9uxuNQB(&(Sr$M><yKi##oTonD|wQ{@LD$_oZGEzfZuq`qpPOFHWia3vnI~HaPECq9=xC}hvL;P<^}W4YjK<>-oE3_k~!}}U4k#!7JYz?2&7~l$7vFzaTvMqpLCs<m6dGEip5e!!FBxIBXfeq!KV(I%UQh_Zd!sNy3U4a!or$iB8RvxJueN4!mBD)L{(J!N$OWT4U&YHoYk!Gi^#3wpsvc4u`G-HSR9Z^mip**55$r%3r{@|TWVLtGwt+hg>4u+nCRpf+sQG1{`Q~px4-`O=EckW=jXq?`tjx4cPgezd}bZN<thqC8icfvoEN|S@Z9<Fb>KVbT_8?x+k<4~W~p(Bhbp#weAQTqMr;DQ<7hgx4t4N<{r3E)S3kab@%-JZUw=8)Q{nfz;<;dNlX-Ktt~$)sb$i9&9J>!~Oqq^adp3%+(^BxLZnJH*7~W&k(hnmt9kY)|znDp4+UzT>h1wdN?M`5%gE5Ztj8rg2?iVBTi;?%m$ogWWc`=f_7%5(i1TQM1%hf;x#AyEvT8#SJzKU2Gv(h8+GG_Lww(D&ljSvnaYn73+%E(w{1Usl~RV@v|m)(e#&;(eKGFEg4rW)(jV@CF~!~SNoJ8MA)c-5i@N+0)`BY**aaf&<gZ-;*}lmGBG^y8x42~^~`BO%LBq7fv)o?{T<PPnf^z0$9F!4=#Wj_(G4H>w{C7mz;w9p`?H{f3R&-uYdRe#fy=iVZ0f=vYtZE|wiJ;##jnv~;M~I6g8!JPs{##2zkUM7l)-ot@VTLTOD7Es2y%voR)y=edZWF&Z^74KB?iAM*Endi#I;4k*nFFMsWJo=NZb9B(N*uiiaXFVQEiMFF)Hv=Ozp8_T4ev#ltmN<g@zsX4Q)tA`jw;qCD?ZA$m=dz*yy!qI-zXe$!S;oLDxEjjxjj_oqzsdjFY$AMP0I$Q-9dB4*>sN|P{kt*bLVHvH;@lSk)2ua=<I;4F(YaQ}t7L>~a#-rotJ~S?w$^V$>f`%b5xvtK2Y2O+~y66`{Y4)(~)-bj@n6#V3%*ybU#e*wXcqPa~Q?u)v%~C@&bXfR^z0w^R^Q@pJp)jgs$g6FJ$O|A|Wtej-<8T@0O}SB00Q24;mIb=1>5viy@M<h@84IPuLOSsx!(k#~S$^rn!dhYlFW5Vqoa@J)Z|zm|AnQEvdmA#}ZpxcRB;jkr%g75v-R-s$`u@pgyI-u}xkNR4Ua^%iP)iA}Bjt-Y5%=0^VV&4?n@bOV&aysv&0;C04TX72$S1zIz5&_HOA+(evJntTn~X#S5Nw1I6lcQ0sN8MfZ<ssaK{Fx_m45UwqOPqE%VjI-q>E`@E*IOaoDHi4^m};+Qf8xH*9OLd9AykMTxm=nr0kc&>NT=K%?`^w`B=P#sa1XtlS`av<WKl`<|Ki4HJ#3lO1?K#eI~l4HX+?IUHNPgAf*Lj=|s-S>kKn+e1+AW{pi_yqJV`n%MFjE8j%HthZFVvI6FfTti9HwxXT`i!5*pkb2J;_p{S=Fs=7gFDAR=ena~{y44mbivnd4Nj3D-Vr#!3<A}>K3Qn+0n8nf%tG8Pao3RTEy$^}lHBkgCAIq!+Bscu2Ul`>Ej{lw*QCsw+tjV8`?1Y|pjq&PWbGgG8~=(ZFhAqIhBWlPNtdMmwRNO$}T^w=`KKJpyFknVChU8E=y4hRj9#O2cty2NJRX<_i)n_vFXAo6>Oa|EJK4~)^R0;v(6Ge|P}<eKAJZeYH?r`{1U4oLhRsBF(P|30JboMMj@t`l_=z4uq>fsTQJhZT1~&cZkuaDVoCXeIh?v&3!39B6wq1<~#6nH23epiW`{7KROKf`x2qY)QUbRM*@R<2Hm98o=b{_5U`?0Ze#@8QzLCT=JdX!@dVa9jt!q$ib*SS0SmV>gYYy{4_PYr<)L*r|KL?Uk!7Ph-hnmcC*<#wk={1-x1*x@7a3#^gsUNU;g>*U;pDj@*n???|kQolzZ^>pAn9kV7yAc-HZ3Y5QxpCdUYnOB^48blSeUi3rzL1zd<K^p;5GZ8P(n~y)AnJH#gTae>LoEL#y#zc-6D>HcMD@N30M7J>#z=uaRldH(WVuij_Ak#l>i-07o6{at&PFm+kjTxmJc@ZOS>!sTa3Ur)&zV?us;HMA`+dh5BM$E)Nygni#(oDmn#+As>i1;?8;?<XwlRLwIK5ujY`!GyK`IdZGJ^RlY<&e9`uwUZ2%F&h=QrvciDHYOz-gPa&7sKjBu{Dvr`iRVa&XJp>oH78|{z6f0Y#P!-L>wmIc7VS|WJw6AjV%0%$<0Utb}RpYUuK0tv%Y*586Hk*9|<F?IF`coPpVX^|(8$blA5H=#=A52x0tR@V$*IK;@y?54##<;PNWc29(9b?KpXGQS>3Ov!FT}qyPP&r^pJh$k<1$-~vYAGNWWviqEXIU%*oM;iNBqqK+r4ahH8TT)a4Geu!tvFQ~HbbK=XW6dodlKbm6h3u^<euSd;LZq}GRFV%9jXmRn<UOYvZXrYkBG!9fgiRg=RoaS;x?(FqCN@)Lj0!7d3y?e7u1b*k`}FnFCf+}1!3X%R|~QEQe=um#zxm<F@*gQ6tgJd32m?<D5_^(PNf7ku}+q9R<W(AFIO8{BpARfR2paoqstIyLO9(DxQQKFSg?=YfOOrpZol^G8N!*P1MrWaRRjAUV87m*7a+00_fpRrC>5s0>JV=aYb7RVKyhq90aF3Zq`Cns)|<l)jKITA9o&n7l6phCTFKoPzRv|tmN7g(bJn2XljxF&jsOyUhP8oRqksZP#;x!444f$_bcs#;j1ak09Qf|Ao=m@Y@VWu{XaOW{)@yz(wByb-k&xFCSKqPmD1e-j1EbEJAHd8i_hQ#I^<+mN9H{jQ19>Lu)mpU}PcbY)!<6Cn*9i0a9J!RT8j`*);S+C|fWU&G{p83K_%mbZka2bxS5zF7MIcA&nH)et90Gm9np+A*p+&iBPYX37jG<mBY1li`>v<du+|&1Ox5w{<wSqZx+@ekcdQ?14le2!u#;Ne#9u<$%<iJ>V^U3Q8Gw(j>3Qb+E32a`>r?_`sy#B3~XkgDTQPfx~k(b7~x;z_JOBe<GVb7_;=RdzDriCBh{TTR09TgW4612U*mVLe1fz(_zy-nH}kz8YcP^>Rs%PT>Ci`(>qpg^8G7#~B8la&U`+z6v^nk@<;(qc@l=1?qIljA8=1Ivel%CN2%a@#%+-7G#&P1<2GQDJ#V=o;WcbdR?^kOCsl9KEhsY`szCiPOx~yR__UH8A5w;(ORI&gv!FS&oPe64<E-i~%Cc+}A{UV@n^!Jx$xP$|e@4a7qJI+7e0{3R3vqA(W#fL$y`PXV{F+BzR}f0NtZixB~;RsyOtf(i^hqy-lH3j))nXyLEZ91C!=6N>LDCB!UQnL+QAbw*v7gpOMJ6&NwmrXn)vBrPmzPS*t<M3}d#L$&sc#oHr(MAOmT8kn<!4L&-_CSw0i%=~=U>_n#PUIa|&?h|6gWO!`d0`eHUh!s8%|`Bo@pGe=~NYPvc<U39ChdjO0m4g8E(QIbVLP!wh1W)ZJgRYr;L0mqh!8)rf4axV%Qi;5sA5KfM9_!Ibq?r7a|+n_{g7KVLLqL-vOaB0U#%bRj)u(P4F;b-p%%g1h~hXtg-K=lKerC$GzdFJ<<4JHbbPw47c{jzDF)2WjH3_?_Ws6=i4uWi5~!n#G&>-83&Zkjn?e_R0TT_P*~>8Iy!^MC&J%|E?;{rttt{Kc=o{P^l0-#@|38HPOQq8GItlHG67jzj>IikhQSCt#s#1VNTav#2Oi=n~>Kd{S{{0<_pnkZ$18+D-~Gjm&<fv$+ebD7yxgru&mh(+xHZXDcJvOJ-^LoVR&$C!)~IdHNJ-8zfC<u(*#v@;y*cGQ%BHL0m>(+IB?JOG+haK<(<mTM!3c_$sf=nyqD08A=259<ivptq;*|29n8auVV5HpH6i2oX|-|E>NO{G(e+GIE<)iycReg>hY!J87eNx<W5aGvQ<);m-02CB3w9^!oS6cz7*|K0HT$YR1`EK3{`q7d6;%VRbIMR1ZRyotV^A-SllHcTJLhH!hUf|Clod@6JV*<cb6ad-PI6^3X&wSRTl!<;nF+5qNnf$3F-rpE6LKykVIAOtqc%@!-d0gw}$#qcQEg4bnjpq4dj`{dSU_n7!^KsG%kd|{t*RLB1qtcK!F12TE!0<MWL-tXGuip5D6KictX?;8z3fv5ah^*xtX+8Ckq`RSVIv>{2}M>m8YZ7Dv&!Av-J4jNU&_nkeD_12zz~f*X(BIv`L#G>Mcw~8!Rh^+A7qH0WHvZL@v+xB#y*P4rr%_xrSyjllh7SSr?#fZ4|@nq+1e}LS)?%`a-ur(~JQKDdoxt*~P0hmG2EfiH54QOUt(JOZd`@0XBx*3IsN1g;)n+8ejuQ*mCWQtI+T5+)xtvLnenBrD*Wpnj)9&h~;Bc9;?0e&J{n+EI(U0oj9&0y$IxCt*3bU#ST~g{XUm_@pfjpzK9|0L+@*Hq%>8WK;<vn0#`DlEIg&*pz5Y3c3&F^ckjM4Gf-D7eL`elyf79g?TR9+w6qNcFrHpx5;n!G@V@olkx?2)y&=pZ6HHwM;Ax3t0=y{jGQK0^hK~mFiGaMi>>yX+Uj{yesQU68;jos6)%uDsw1BqlOrD`2HCu^d4?Cck04m!eqlD8d5b9Hn*oLwGI5u02Niqj(5B{z;U_)~Ffiz3COciWm3!s>*=set4rJgufaUT=ag4G}bqEKf}Ytv}J7`)TI)q99am8iF9byG~hg5uDYQh-m|D9V|nx9#lx>8TU|mKn7;(_I)Cwy6!lu;e=lZD*)V`Z4DGyd30pR8+<!znN=Mb=wsD=6gLDvVaNYgVB*Pg<{d@nglSQ{K!BLQJ{O`vuDmk_X2vP;x$oDeCL>Nc3j-o<C~|dt+s)lkS7&Q;Es+5gNodC^sCHmN2#O5C=o=(K<*polt@ugv&8NDx~h*$eVRc-^y7%Y#K__O!v!qnsmdmM3iqh6)7+Q>DVgXw;!Mdl1oxxF0b%mT3+GJNG&M=FiUC2sIitPpeegr?Jm|J?+IQ5T_wWXN`Y?L<hYz7sU^-ggVxx1LUQ1G4wo$>7sXLq?-cAi^)*R}3aciVuMG<CRmCUr9hs|O@yd4*6Ba%#1rPn3CI!#ELU*%@a$0Z}|`Ilm|Z)Kk7`4y#KLBRNq&eNVsN?pcUS2#gvmGx8>eAsF%b1_<zsj0f)Rf>+G*ivQ{VQDLh<xwJT@R;ofbM^>@u?4<S-$NNP`|<Rzv1=u~B5^Wcz}%Rov<y@s4Bj?Y<v7xfb%@cDLCCxXS8zreJXl|?buxAmg@&LJ6l1!VH6A#aRCYs3u6nsYjS;Zw9~c3gA~cDJ)r~|!m@Ep1!ZZQJX&*|o5h|&oOO>(mYAV_jxmayjLV1KYmnkP@)zkS6zpWP69Fwl&B&Z5i2+Gy{0FiRQ?P-xWdDyD6S~M$E@AVW2UYoBzR14B$F|&@u_@Ya*eDlG|J4^sS_MSkG^h_)_pD=&%VY}sOgO{0+g&L~>5_>O9d_-{ojhKjNQRyR2gzLgv!pYOmi|xd0Nn32<OUf?{)*3V-@v2OB%Kib;6jR9KEy%<)h1=>uKv6F*5haTX=AvF@x?Leoq{&vm>6^NqNwiT)9)~U_`-V<(dL8P*LW;ITC3%aLObvD3iWZuoSGPH#`{oh``^pC5(>UQ5l3EahqB4tHX&f%aCTDyEztPaZn+{*LFxv`RTX(+GO)*!}vYs4)=Qc-Hcp5C$y0i2kZ_vF*n1E_iG6}QWqCO$mreM=E(Mdeen&5^CY(qfGRCCK(CRnGzzUsC_Sbp$AosTI^ip(;;&%v5dS6>=TQ@lMiJRiICn;0gcC@t^znmNYAfuguy9hP%(qPwpHA5qnC#g2V~c>+cXs|<h=Q}hy8>URa|rCrg^jggSLgFFxxTE+u`!+NM;m{!ezFzssq=GLo|+L?|_`k?_O)=zF|q;Ks-7k5PTz*Z^+yCt=UDjyFn?zAzmS)JNOH@3J_Go?TjLRKe2d{_g$2xGxjW+KFa_+n8=J|Jcts=E_*Ocu^?tnq;UgD9v%KT@1{|Migq&2Q+`<Z@z$Um-s}MXhaW>2Jo4AuMKzdI&P+%B=1?QJ;yRcwc?}%Z~9z=)i%XB>M+kq-G)!hR{<dS_GzOoMqj2z(sOnch`~YuouXt2<}&abx03}y@J_BiL_{P_K_`?j1Ex-&~xQ|F-Z#r2tu^ZIuX-{wXR4>3Txqi=^%af0fI*fKOZ(MB&S?<`0`4huTc-tQ9-<-VH`Vn?o?(*EMF<*X1Lb2=pb^xK8l)r+sWrK<4S>W(wLbmM4UuC=&En}4Lo4tzBo^ximn?I&u`Jc+j&X<kdH_s&WXC}@~I8hz;U9r{zfyNC6uf7bLG8_|B7=WL>(3>DraU%k>zzK%X~3)Guo?^wjzEt&%-od^`zw0u$|b-Nu!oiMWv0(An!aod(2l^Mb^G^gcmOcjG=ptx2dI?%!MNf-rty-g0OUs;7{03Mw1J*e9{>#b)_NZuy;TpnG%oG#hgz^n|SbsIDO!b*h|rSg5Q9BIV3+gH8JbG8E@~&D%-+Rd}DUo6Dl|<N3Bq6p#&c4=r87qPP`PyhyuK5Y2V7z9+mV2ZTh!&4JZmPZx{QCi*i`hYcUVWV84^qwkrJy(Qn+6*M7><jAKf+qRax{b4!oMX_+QL9Mx%97FAi*S>*Gw@L5z<URe}9zo+~NN{Sz)$*CwQw8@>>u1=?cq>wwIa-LG2dKfECu65f(v0RjAd)9o=zy&+)J$4*v<zyfdbxP2QV!$wmTgyxQwiBjkKty^2u|8<)cE0e;0LHZYg?SEOe`b6Y^g<n_^*{23uPHO#;AOrr5knhkU}ll&8xxd?HxeR5p8*+zfq^C<(bm!p)N)%LK0~o%iU-a<M*Hmf=D2xr=Rf0}-y5CoDT>j^nH||hznW2{MlhH4#)y3DwbMD0F<LV*F6I`xsKpobYu}OD`r5Zjhl%+$aAI`yb2CWI4zM+tMSD-T9UMJ|F-J5tNA1ive=~o!UZn0Ii<(zaX8feY0v~{{HLnU`G4nIew{RTPWubWIcHP5O&4UoK{kq-py4`HB?!Z5ZY74x?teHX&qp_+_Aln93?pNMJROns*Ndhe-Cfk<P++f5m4q>ejjI7OL-7f<FTfZPn(BQ2r6TM8S0hB*W128Gr4im?|Yr=QLAja_Itv8IFJ$BGluZ1KrO9+226+4R>hDcEJ6y)a9Z2Bzlrl`D-Cr{-}(izIr%t|q<>k_-A4Cz*hZbVGb#)(aT{*mc(>}ZYt@OGwTMB0pgX-v(4uxan(j475ra>A2|Adg~ey5-HcDE16}(w?ESdFv3SARX**R~^^d$>?C0>LuzB{-|x7_N)!gma$4AC{$%K>j%t!U2w+&b)S_A5<R2Lf}nKC=nfg)ZY@v{*e#Hn72!`I5qK6X{F8}pWlHEnUt#Eo5KJ_zzlXoK6l;sWIojN9zBd9kDTH_@HQQEGgSK*^5H||ZPK`OK7|l#Y;vQsBKz%^K1Dx!zb*)!^PtN}*g<jhNTK5<LZ$^H+5muOdB_d66YAAXT<9yn^#v!8(vszPx9<CS}*QPE%1-yU`SX1`kd?0D^w<1`gzD_Y3c6>q{r*1z!;f>%o5$;@pU@JvHvdHanqhSUPYniFU1{~0Nle-ZLBCMbroiH3s(2WV8U<3jBpmQH9zgqbgh8kNykNZ`d*Ld<LikHDdA6}v36|C)Rz9SPB?bUK8Lxk}nm{PpY6k^0ZZdaHMZONhX-Au)|&V&t(CV~8Mz5Q%N&E(_+hE!IDFFcIxL_oEm4P&0diCCZRJ^w>*Vo&f35dFa0D&48pRBcbg3~*T$NM{&5q7Sx_Ci!0`aHfjI%?*uPcYyJ{tqqqyr)wnzWB}W%2<<n|{`b;I8}xP}bPD`V3Q*`Yr=V3XG4`S$G>&v6-{z(l3j#!Wap(@zt$d$z6o4{-O~paCU<FOCPSdc!mjO?F(`QPfHQ~|zfJeS@1T0J}jFZYmJQSsSZ|qr9=g9?#*X3f(a~(}34%T|d)v_vGOjk#@e9E2CKJgb!I;V}+Je(8a0(pI+mI=<~{;+-jq<hwH`^~o=^KBw<?KQ7<d^{jD{9*Hn$@2F3=q1L(lZ4Wf+@20zm=a;q5^`Tpw4SGcQd+!-e*dU&Ze-At0>fxetbWA>`7K@3n;zCm7>ul)QBS`vp*Wg~5^-=fXAK=e_im&|J8!}-ozVS$@q5O=_~5Yy!s!D?J>GbXfaMVUEO6(lKO~3(L0SB80b1N462!UFS@$^<o`8%&Je`Yf=120(6y65XX><a`XQp(K5*tO!D7MelrG?GYjY87l%+!$Z^3G-I<VlCe&!~&&DM7T69}i~Np5U#$U3NO{-uoB<oI_0w@zc@v20rLFdOLG&KXyI#RhP9lzLq~TyPz2++b!A|MFDLz5`P0U=Qo@E#F7TWpC@h|&g~kJ#lWDu!8&i}@0@?2B=p$vTOd<BQLU=y9S<80ZSU{e^zwInaw|eTF1@S4sIL3EDXYB1^tfjp3R-tWICmvfV~OX^{ZVI8$ff%J$sg(vH--J?{wpKh@BmvJYkHvg*R{_+8MjRBfdL7MbDB*VUm(K@to>#u@D|~pPN8u@sIV~4rPvYX6D)Lbu_&}QTs8DNEuUkRX;Rv=fgZO$fHq@Tdlee*u+}ejrci;{b3y8#5r=^O6QEh6o7f(-<7)&pUxQt800S8ZeOM@J#ICEZtRB;F=pDJN=5$?yH}$k7kiVe1XT{t4iA3xo2WYpKw|7`ok{=BDMVOkbUbCR#vE}t#+#Dejp|`RcfTwCblAM?h`aZPY89Fk<Y)A%YjQB%{3#sSiiiQVA%F}d>AP{t%B27t+7lw59q=pC)l~$QC8cWIoo9jV2VE|j+86HFdScbk4Aol;kvAb%q??9I2mM^8Xh>ENDX(B3~jqvb^9X7sF7zPjjQdvI6MHh*GL1A|TY>_g^+H1`%#YNpwJs%i{WBQoFtut<>2Nuj_%llWbt(z<C%ZMO1&BiO`4WS=Sd+teEb}SkZH;N$*rj<VFcWmnXp;JcHa%qps)gZIA(n{0SFNH9Xd1rB(zs}1gP&*m*lDQnPmT@Cf6WH5_E^BmiXdB3XC&~Fmd}cR2z9M8rCOSVcm|dF$2)uvcw$LIY3s;`3m`DR)>RZ?dHq1hAl)l9sMw5W&JSGjIc6B4{^t^E%WGM?2L=&T{XH;Sd*yQNnJNd5$!MkWrv?k(QX+TdKZMolCtF4Wma9p8Vqc@s0e#qWaeK=y@sj(O}*X#x>jyVtp&4#YhX4rSf&4+QDq1{6)V?Yqm*N|bG=`Hc2dyO^ff=j!*jF|qej2qY&1V;_;C8Om}-$5R{l!unF;(Cb|s28(n?n3oh=!qAS^Y1?aFlv-_%)uNYIQ^*x7nJp>-%hAjXM+(agt<f^MAv?KRYu0Hn4nX_c(w308RVkJGB(FdyZ(Sykk*Ce@~#4^@ArfpsY)!)Gk$x+5a$zCJ?^KAW<h})rSxN*Irg#pRJb9vE|UZ8$mmuXfq0*9<cc?q%+fRH8Mz>E+TJnT-N1J8ReR94?L$KoAW*ai{86n@l5k^rTUzh%llEEn6d3Qma)iXyFs_yKEC&7@)}p59i$@U__gPDww!U_2wU4anWc%LZYId8C9$ELRQwU=B*QQENOxMVVZ1>X7Q9QHn^6D^&eK)A8BK5=6XHm+-B8=*|sKe4vID@~_Bnr|bu2@{8Zte3lPU^sANm>Oy-Q^wDYjiBMz{Y$(?O*2oy4KN^1BjT2BZ_fN`sNys*@v*`PQV+p(8N{*6xN3p+b-E2Z>k@FHTIRLV%BHB{`@-s<+q>ncYl8K^7#*MRdKIh@b$}IsD+bC|NKusjTSuZUeks)lfQ{&rpwZq%E>pKUD1m-o=cwNQI@*oqzaAm%G2*Tjq6Pkm@@&_dY4O-zo{LrtbJFN1V!B02ZSlBaNlDdvVZl!X0#1k0ti|R4@&Id9Q*1{f+JrYkBL^$e=YHZY)rV;l-9snl`3I@%HpR`y#%K1g`9O$S{q^1MAQi8@Rc6I7Sz@}QWJ>53ZnPI(N1<SdgjFFuX732YXUQw0hU%f#%vv}Y+&|=h!e;d#`l98k{x9|K_XFL8JJOKwNvB(yP-dH&$3Ay+&Ol`HiEHaEHgrkQV(94!3xv+L$?=eTDpQF1xaj;svNQokIdVJXD-7tyK5aM_W47d4UTvc3?KE308(F(!Pq10{`gT`D`!xhju}<%3HBNujKCaoTu?xzb~WnhNv;jU(W6>4+oEc!QL%FE_e9<hLqv~4iK}T>nPw;<pxD%N+|(DmvGa0RwDwjY#q+k0PyA}Ivqx9@REXu4olSf<jcxNFR|M;9`~Jv7vFP52T~;kSLZd}+cn$SD2=I(WK*1>px7RYWhr_$a<@Epx^3`Z{gx$Z{_M*n^k_y{^Zu2I_ZC>E_%AXo({*}?@4~{q={Xl2a9V<`d7@)`&TH>HgQVN#zRv9;73_&^=bSE@LWc3zW=Wc%^&d!xCJQt5tK(x5-Bdw9J1GiT6^eNsBl6Q`VU!NLwJy?Akgnca3^~B2T^t`8rx;|teOc-%d^>t?zo=odF#QBM4%83m%)t1>Fyy&wlb|YLH7I*<egx~uDPrEaC1UOz|rjD=woUc)Ef_ePqp7Xyp$Z=iecElJ->48&0y?Vv~5pW^dW=9tnNrw~LRoiGcBf6&@dp4|fnxKTX3tuNS_Eq;ZSL_{960{N7D)d6E%$Xf3V88s*MS!8SzEI(A^XXCrEX$ZtN{nK6`_jO=xS~@s`b@_Qe(Bwnk$T*%qm3^_c-(;k?UAD{qI>^`3rY4cuR`%|Z8mNN>Cvq=(E+SDxze6K)~R<aP+3m=rJ3&h>hxyE+4_O4_aUxMC!&MXL2dW;ij!-z@jQ&m%)RAdwb>8|e|I_t!XS)9--<$)dzrds=Ez?}_5qo9Kt%``uBik-Zm590Ta;FI*`m(&HtlP{R_PP#l*W;O*tO1DyW`onfA80rRr(wA>_wTHWar+8zt-BevMQ_D!M%bacyVNMI;QF*-tEq-@|9P)&4pXy-~rb}k}w+}@bqg@tEpU`><(XQ(MfUFhNd%Ps}g;5Y&|vTpp-!N2GcPTtkgkQmv{?c+qu)LA;nakEamq1m_UGjT%Xt-8{c1p1x#&cES2hcrh(L3Uo2{G+6R!4j462+l<hxWbPU=d#{k{Ij`4h@aNf)yh8<ri-%i{1H}bNasdOt}9^z))c3roDy{5iis?j(f64%8Jvx;{IgNBWu5mXw`p&KFvDL`>P7*x_Z@fZy+8JJo^pgsvRN4IO7Q&Z~#;pK5@I5NQ+0tKI(;vQD;{U^>P#d*2pY&{g3(6J-=Y75$Ii3!^$qr?qffpt0hL2~2%g=Xl@#)a*~)Wqn-79mDR<ui)ecf_XdI6mO_LFmg1UzK6^Y_V1?oNabz>K=G{`i1mx2mcB;(#AYK+Lg3@PSv(B0w?nT69;Ecafk9W9ab>EYOIeC*g0%zzp)E<Z>h}->aSWd?ML#=Q)cb5zeVQ`1PAEvBxjwCq<6>r6)Ug@iSzsD!Lzm53^4UE=%_xj&#@6aQd1jberauqBpKwdS2n2~sd37Nc#<Hw`ZAq4_43f%nC@KvWr2b^CjehvkJPrU8t$cDADW-(Lwl2e@hQ9E%k9PcCod?OCAz|4CeW&r3iO#wY)RSU%oBPu*{7B>V^oS|A<3dB+`kGA(~&8bcRA>uN9W-e2s9(Z-;GVl0%;n6ayku(X?&X%vHh~xsGJ?dZ%W-bEPS5ULB#zs4TI40N|pp+5hcuzt0FEUo@TWlF&>3k#+aLAX&t&nS@EO}qz{SVMbHTh&!U0A@K=(!nVn)#Bp1|S)6}nK3+A|U13xb5b_4{$pP#?!dy!BRw|g^BT{mx?<yZ1`sp-027w^|()pt~aiFxBQ)e@y?`k$Puv??f(@X9#P(Hp$RI90KyoLhk^_51{{hqkP~&enIIZF_1T!;&^kGYQNQM=OH_voc}#cdHT(^0jSznUoFQmvshHrT-Dh*g7eA4Q0&=gx7~(DD2cAQw&u<8f$9g=Of@+`beeb+l{8?LtZSF8<8Oh0k$W?m+f2@r8D1&=lUV0HG_X(dn%A^dnXV?n2O}0D(%fn7O>*LR9{cj?lc$vRbcPG9qoQmpKxT^L3aE$$oe6WdNkUd?|KbclhI+WP990p`^4B2WQZDgGq)l!8EUXp0U_dw<cibNvMb7jf8Uf_afo*GKoz7veJWf}zlM5YBR^J#OG(EG-S~%g3z*9vf#n!_Q&1Oevz^k}>h2xA-aSF$+E&@!f-mKjM2(?z%e(V$y-Fr>ua3k8QUMVXi1}HLd&#O<H(hJadr8+?+u-*v0`L4F@h*P<Vx$x4d;GUaBriOj>P*qCYPnLWkNR(@LsSWM1`Q&ymP`rXLM@OTaH5b`Nf>7m1c@w)4UUSu{W0@r>b#fdJr5A9L+pbM@;jx4q4<XRed3+I6zCDXt3bP?ps<@M3|V_|eb^kD)^Xnm7Cw33P|+Wq#EdEhj0#6FvJR+{BUuM@s!a0}dS-kA^QAvP?LdT32>dLN<`m{2DZwyxb>nB|_>uu5y%^H_<3^#f6<ZR%Rb?WD$au0RI??K)7VBM(!kMCz;yjSQ`L<fDtf-+<fhHj40{jbuHIYdjWPMZ0c;`)NC5lIvc6^8I_*6}X;ZTVTX^_+goygXqkB3I1929s)28(GDgXSUU<-4{T(6ATlCB^Yw1o2d7PK|NMl}@+bKq0oLoN2mx>H;lF`;nrf_5=ad0!^cdFLIz&3wAxxA5cC*T{~eCA!mH%yG=8R;qCw5-j($xas=VOV)<o3%X%3ugB2pJB1L&l9vy@RXlxV=1dMl`75_b5Ree;S%<N$+%0BISn65siy1Tln>-#?5i#?DP+7|qL(GEBv9ePpAWi}Uh>!qB}kNa}Ye$d~B4d(d5jJQt}`A|yv(`8}HFAFN)MEN@aAqNf8?-X(lVq`ItWqOWePG;Q9`-rNhlcI=>LbZ#nvTnktN)d3^?8ZBjs$iQxX|V(bcgQAeHP9(_xCpisrEWf(P8LDtE|Wt?wufpHt)`IO*Kl}$I3q4u3ItuTMerSGLL*Btf}~mk$TlU7DIQwhz*@QXP|7d|-%=$vs;;+8sCVr`dGRzqrtUfMmlAWH&QiqFHenCZuQ5pmZ(UuE^_KcDEi0a3M_+=N7383CFsWK){nR{axI6PO8FB*&G8>G#Q9qa_oe7+3a6kv(M1MQ?5I{xH%6Cd7to?|kZ|*d!AatCN3e^yoY^i{zp=49<R`b8sLYvhk+?}7_ubzbC;x>u0>PKiGJ*0tfBG!I#ZKMo8Z($9qJ84ClJ=!fqznO|!?6+sHdi;wPXh4dT8zU^bM6kKqG)%r?Fx&>GLpO0nmq;ybtOK%BPdHEZj*4d&qyjxS&fq$#u^f#WHEs<$P?MC|R-+y`AEJp@Lv&5vT-{$-VREK;((q1+usv)BrDYRg9FCjS-$&uqOX@9O2*#YfrU&GVWG(a-n>xwJPJGX*@@?-km88FGPz@P|VlR&zkHvyUy2aE=noiydpE=f3UCMD7Om^7AL6K<MsF9+bz5KK~jA4g?RNjP<OE_CzX~5IU7WS~VQW#tQ2znP+5|~>0Eu0{YhH6`d)bs$J%v|2qha6^g+giTF@@8$+y7!)~8mi6aBPr}x3YKaVyBilK%ZgN=!K1luMxYiAs*op()>SKqVN|WR46-XN*~OVlH<ittdQzVad5kmt<YugKoqS}bGdN7_KGltOd(wt$QuYl>zPT&d(a|~w%#&5@ShX%Tl=G9@xRmYeU__~$c*3)m&m4Jdq}Y4*X{8#RW$H%z1=8!Q5qjp^RhG-w)vRzAIBRM>GyL%9X|+A`4Vt;(@KLn#(jA44R&jFdN1EC#lhEv%jTU3XH4G`-^NU<~1SB@DH3W1?Cia^HfijysN4~b`gOiCF1va08SF-mD>sWuTZPrSdgW5_X)6O%}!iP~)u+BoSx<pfR0!zMnq9)!XyZEysDD3VUlZ~wjlbC1b{2md_KLojo1NqWDY$R6EVC4)3-wkrkJ7QRt{r+$cnAgL8yO{O5!^LpeE=J3ucRgQrM@4(klaFVeVkQ>X9WfWZ*<dEx-Jw8|8h$Cw&6e*Cx?zO#*VQMncqevSdCoi>cVhpvg4^|gBMf0oR6nbvgph4Cl_;F_2{s6I`f*JPW&VJ_wn!T)iox-LwmXO}{{#PZohO!NncrWrMIDbYPXlE@S(v~O%VR_ZIB={CRxbQ8Dr2=VTw1ocx}oL#mf_LdZ|>Zjr9EtS&@t*0u}|=q%++}F<`k#&$t)6PL=)-RYG7qY&710Gu>R8-+Az?B!9SQOQ=&?5_+c_iN0jQJ39VbUeAU1gTreeq%U4EDcZ~leocEWZtWyVT0IbLKHilguWGh1g_3B{AlO}XO7I3~mB1c@ur!EFy5`2B{yo$+ohx_eX1*aeu`P8K1=rnx7s80Ggx-1+KlT*yX;(+iK;n*GUaXURY2EwZWufH7Bx}8lf%=-5LRQC~$2yfpSDR`r`u>()4Y#A})?vS_EuJ0D6KXA43Z%AW|Pp&>J%7;cmgxmr5V_*5!qTCbaE)nk5!5W{5$MP_ipI|Kl9}E5l)|^~-c88!^`E0dD*Fl{MKZ@1eJ>*2q%jZBO|Izj3;AIaqc#OBc2z?r~vLM9YMN!9Re<wDO=z;MlX><~i+m%j4m%CKMKK(-~-ycFAt>D)7Ev<G~aqHr`TTFt_tg>TF6|g`*9Er{bBXa>NaWk#XY)4l2z0KOE+Mp;IM6kemksy2kq(O26d{B&7rzmQ$_UxungY6zt88_G#i6RGE^~V=uSfZH-4yEga`r(jOr0~*mdSXKz=msz|w}jId9waDx#t-^r8!|bEQ68)q7|*1b7A*6R+bK{;#&9MB1V}rwjeyDFR&{HV>~#cw(V(JdV?&ih_#q<IoMu86C~pFu-U&wfNXK@fo$YWGZ5rxLDNi+zrNQF>QOU7_AFnilOQXhs`lK(3qJ|!9s+y(8l8{Jmy>9QWpny7j*UvLEX?B?%5;0Y<8gBMavURF&<ag%Vd><{f!jwEbid~(LWJ*ryMo#)W&5!#%9U>DOLAKa!bVG=N;D!b5gv9sxoIF?5?krf8t~sDa>o{~1u8$-os=ddF{-rk{Zt7Rwf+{1g*P(#PuJlz5r4U!xX=e`P{pG>kA#EmMg;*~#Xu@`b2MqO9g;W4V5J}39UXiHoypOA6d?dNM{Tz5ZJNH`nb_xzAWOJwcIq444x|M$p&M*yJpL(AelMKYlyPt?g2_pen4bvnbDe!u8^0rB=+ca=_=zWrULP}E6v~}4sP(>dgD+V1MrdV*$pHu<M4?*%X0z+JW-H;ptF853DYf_O0kM*Qsk2n6dX?zMb-4BsA%KoY(NAqT!X~P2Z=A0zzuB{$+a4*|8-RokIp<#-q7&_`yI=0lm(M-hjs<c}l57Rm`ny(jctIYZ=n~cW8i{wiBnV{ZE%r6h7#`*LO=nI&`o8_0TOY~LQWfq*QSCqk*_lQR|EHjhRZNMp{f+a!4<Wfu4nF7T2rsa8X_v!|)LV>Te6TdF=gG~`${(1S^hu<$ggLmU}@fo~sCz?d#&-l*?bWbYV_%qYNH(CYXOm40Q%M+3y_$jkr;2~5Cbp*!5(v|2773CtUDi7suiq1<Z&m6Z~$}5Ft%5&@(&CV+rf?}}+Mz5kXlE0obBj<zoPY`NQqjCnc?nd5VPS9+mJ-#6W1#8MTprLpP{s^bVUqd3n1ib>2#1F=YIO7A0ZE(<7O0>=x&_AX9-QSl%;`^EcFU>OX)yxk_Q(?O8opJI<pmF*W{=euY#Iipac161<dSW)3m+fNS?~49xwitF6#bQ+SiqUd8nva&<j<{YdN6XHzJ?sqzMW^2_ME~-1YT<q>Wr2|*W$T!>d}303p9*Xl{fdAJ9s>2{&7j?GDU5De(gJiN=`8S=z1x+~u%})<70`nykoDzF4>;<vB{!XRM>ew<o&E*fp#-h', '6409d425bcd0838bc0acd6cf1e396fb68ee730667c278482155927a1c397d2ba'))
