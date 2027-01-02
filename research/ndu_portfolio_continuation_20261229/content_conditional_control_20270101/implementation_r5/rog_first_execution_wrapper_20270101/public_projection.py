"""Explicit non-executable public views; originals and private receipts never change."""
import json
import re
from common import canonical,decoded,identity

WITNESS_SCHEMA = "hepta.committed-paired-cell-witness.v1"
PRIVATE_KEYS = {"law_witness","loss_bits","sample_image_losses","video_losses","validated_rows"}
PRIVATE_MARKERS = ("law_witness","video_frame_mse","loss_bits",WITNESS_SCHEMA)
MAX_DEPTH,MAX_NODES,MAX_STRING_LAYERS = 48,250000,12


class ProjectionBound(ValueError):
    pass


def hidden(value,reason):
    raw = canonical(value)
    count = len(value["rows"]) if isinstance(value,dict) and isinstance(value.get("rows"),list) else None
    return dict(schema="hepta.r5.private-subtree-omitted.v1",reason=reason,
        original_canonical_identity=identity(raw),rows_omitted=count,
        original_retained_privately=True,usable_for_execution_or_restore=False)


def redact_path(text,plan):
    substitutions = [(plan["root"],"<RUN_ROOT>"),(plan["python"],"<PYTHON>")]
    substitutions += [(path,"<ORIGINAL_INPUT>") for path in plan["original_inputs"].values()]
    for old,new in sorted(substitutions,key=lambda row:-len(row[0])):
        text = text.replace(old,new)
    return re.sub(r"/(?:home|Users|workspace|tmp|mnt|content)/[^\s\"'<>]*","<PRIVATE_PATH>",text)


def project_value(value,plan):
    changes,nodes = [],0
    def walk(item,path,depth=0,string_layers=0):
        nonlocal nodes
        nodes += 1
        if depth>MAX_DEPTH or nodes>MAX_NODES:
            raise ProjectionBound("bounded JSON projection; original remains private")
        if isinstance(item,dict):
            if item.get("schema")==WITNESS_SCHEMA:
                changes.append(dict(location=path,reason="paired training witness omitted"))
                return hidden(item,"paired training witness")
            if {"capture_id","image_mse","video_frame_mse"}<=set(item):
                changes.append(dict(location=path,reason="paired atom omitted"))
                return hidden(item,"paired training atom")
            result = {}
            for key,child in item.items():
                public_key = redact_path(key,plan)
                if public_key!=key:
                    public_key = "private_key_"+identity(key.encode())["sha256"][:16]
                    changes.append(dict(location=path,reason="private object key omitted"))
                target_key = public_key+"_omitted" if key in PRIVATE_KEYS else public_key
                if target_key in result:
                    raise ProjectionBound("redacted object key collision")
                if key in PRIVATE_KEYS:
                    changes.append(dict(location=[*path,public_key],reason="private training field omitted"))
                    result[target_key] = hidden(child,"private training field")
                else:
                    result[target_key] = walk(child,[*path,public_key],depth+1,string_layers)
            return result
        if isinstance(item,list):
            return [walk(child,[*path,index],depth+1,string_layers) for index,child in enumerate(item)]
        if isinstance(item,str):
            stripped = item.strip()
            looks_json = bool(stripped) and stripped[0] in '{["'
            if looks_json:
                if string_layers>=MAX_STRING_LAYERS:
                    raise ProjectionBound("nested JSON string bound")
                try:
                    nested = decoded(stripped)
                except (ValueError,TypeError,UnicodeError):
                    changes.append(dict(location=path,reason="unparsed structured string withheld"))
                    return hidden(item,"unparsed structured string")
                before = len(changes)
                projected = walk(nested,[*path,"decoded_json_string"],depth+1,string_layers+1)
                if len(changes)!=before:
                    return dict(schema="hepta.r5.decoded-string-projection.v1",
                        original_string_utf8_identity=identity(item.encode()),
                        original_string_modified=False,published_as_original_string=False,
                        decoded_projection=projected,usable_for_execution_or_restore=False)
            if (any(marker in item for marker in PRIVATE_MARKERS) or "\\u" in item
                    or re.fullmatch(r"[0-9a-fA-F]{16}",item)):
                changes.append(dict(location=path,reason="unstructured private atom material withheld"))
                return hidden(item,"unstructured private training content")
            safe = redact_path(item,plan)
            if safe!=item:
                changes.append(dict(location=path,reason="private absolute locator projected"))
            return safe
        return item
    result = walk(value,[])
    return result,changes


def verify_public(value):
    """Fail closed on raw atom carriers, including valid nested JSON strings."""
    nodes = 0
    def walk(item,depth=0,string_layers=0):
        nonlocal nodes
        nodes += 1
        if depth>MAX_DEPTH or nodes>MAX_NODES:
            raise ProjectionBound("public scan bound")
        if isinstance(item,dict):
            if item.get("schema")==WITNESS_SCHEMA or {"capture_id","image_mse","video_frame_mse"}<=set(item):
                raise ValueError("paired training atoms survived projection")
            if set(item)&PRIVATE_KEYS:
                raise ValueError("private training carrier survived projection")
            for key,child in item.items():
                if re.search(r"/(?:home|Users|workspace|tmp|mnt|content)/",key):
                    raise ValueError("private key survived projection")
                walk(child,depth+1,string_layers)
        elif isinstance(item,list):
            for child in item:
                walk(child,depth+1,string_layers)
        elif isinstance(item,str):
            if re.search(r"/(?:home|Users|workspace|tmp|mnt|content)/",item) or re.fullmatch(r"[0-9a-fA-F]{16}",item):
                raise ValueError("private locator or atom word survived projection")
            s = item.strip()
            if s and s[0] in '{["':
                if string_layers>=MAX_STRING_LAYERS:
                    raise ProjectionBound("public nested string bound")
                try:
                    nested = decoded(s)
                except (ValueError,TypeError,UnicodeError):
                    raise ValueError("unparsed structured public string")
                walk(nested,depth+1,string_layers+1)
            elif any(marker in item for marker in PRIVATE_MARKERS) or "\\u" in item:
                raise ValueError("unstructured private marker survived projection")
    walk(value)
    return True


def project_document(raw,plan):
    original = decoded(raw)
    projected,changes = project_value(original,plan)
    verify_public(projected)
    if not changes:
        return raw,dict(representation="original_bytes",redactions=0,original_identity=identity(raw))
    envelope = dict(schema="hepta.r5.explicit-public-projection.v1",original_identity=identity(raw),
        original_bytes_modified=False,published_bytes_are_original=False,
        original_retained_privately=True,usable_for_execution_or_restore=False,
        redactions=changes,projection=projected)
    # Location labels refer to field names, not a second copy of omitted values.
    public = (json.dumps(envelope,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    return public,dict(representation="explicit_witness_or_locator_projection",
        redactions=len(changes),original_identity=identity(raw))
