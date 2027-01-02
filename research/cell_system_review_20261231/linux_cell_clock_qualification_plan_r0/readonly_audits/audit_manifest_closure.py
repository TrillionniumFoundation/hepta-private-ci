"""Read saved Cargo manifests; no Cargo, compiler, build script, or candidate runs."""
import json
import pathlib
import posixpath
import re
import hashlib
import tomllib

ROOT = pathlib.Path(__file__).parent
texts = {}
for file in sorted(ROOT.glob("MANIFEST_TEXTS_*.json")):
    for path, text in json.loads(file.read_text()).items():
        if path in texts:
            raise ValueError("duplicate manifest " + path)
        texts[path] = text
docs = {path: tomllib.loads(text) for path, text in texts.items()}
workspace = docs["codex-rs/Cargo.toml"]["workspace"]["dependencies"]
selected = "codex-rs/hepta-infer-worker-host/Cargo.toml"
PLATFORM = {"target_os":"linux", "target_arch":"x86_64", "target_env":"gnu",
            "target_vendor":"unknown", "target_family":"unix",
            "target_endian":"little", "target_pointer_width":"64"}

def cfg_tokens(text):
    tokens = re.findall(r'\s*(all|any|not|[A-Za-z_][A-Za-z0-9_]*|"(?:[^"\\]|\\.)*"|[(),=])', text)
    if "".join(tokens) != re.sub(r"\s+", "", text):
        raise ValueError("unsupported cfg token: " + text)
    return tokens

def target_enabled(text):
    if not text.startswith("cfg("):
        return text == "x86_64-unknown-linux-gnu"
    tokens = cfg_tokens(text[4:-1]); cursor = 0
    def take():
        nonlocal cursor
        value = tokens[cursor]; cursor += 1
        return value
    def expr():
        key = take()
        if key in ("all", "any", "not"):
            if take() != "(": raise ValueError("cfg paren")
            values = []
            if tokens[cursor] != ")":
                values.append(expr())
                while tokens[cursor] == ",":
                    take()
                    if tokens[cursor] == ")": break
                    values.append(expr())
            if take() != ")": raise ValueError("cfg close")
            if key == "all": return all(values)
            if key == "any": return any(values)
            if len(values) != 1: raise ValueError("cfg not")
            return not values[0]
        if cursor < len(tokens) and tokens[cursor] == "=":
            take(); wanted = json.loads(take())
            if key not in PLATFORM: raise ValueError("unsupported platform key " + key)
            return PLATFORM[key] == wanted
        if key == "unix": return True
        if key == "windows": return False
        raise ValueError("unsupported cfg flag " + key)
    result = expr()
    if cursor != len(tokens): raise ValueError("cfg trailing")
    return result

def dependency_rows(path):
    doc = docs[path]
    sections = [("", doc)]
    sections.extend((target, body) for target, body in doc.get("target", {}).items()
                    if target_enabled(target))
    rows = []
    for target, body in sections:
        for kind in ("dependencies", "build-dependencies", "dev-dependencies"):
            if kind == "dev-dependencies" and path != selected: continue
            for alias, value in body.get(kind, {}).items():
                own = {"version":value} if isinstance(value, str) else dict(value)
                origin = posixpath.dirname(path)
                if own.get("workspace"):
                    base = workspace[alias]
                    base = {"version":base} if isinstance(base, str) else dict(base)
                    features = list(base.get("features", [])) + list(own.get("features", []))
                    spec = dict(base); spec.update({k:v for k,v in own.items() if k not in ("workspace","features")})
                    spec["features"] = sorted(set(features)); origin = "codex-rs"
                else: spec = own
                child = None
                if "path" in spec:
                    child = posixpath.normpath(posixpath.join(origin, spec["path"], "Cargo.toml"))
                    if child.startswith("../") or child.startswith("/"):
                        raise ValueError("source path outside repository " + child)
                rows.append({"alias":alias, "kind":kind, "target":target, "spec":spec, "child":child})
    return rows

active = {selected:{"linux-cell-clock"}}
edges = {}
missing = set()
external = {}
iterations = 0
changed = True
while changed:
    iterations += 1
    if iterations > 4096: raise ValueError("feature fixed point")
    changed = False
    for path in list(active):
        if path not in docs:
            missing.add(path); continue
        rows = dependency_rows(path)
        by_alias = {}
        for row in rows: by_alias.setdefault(row["alias"], []).append(row)
        fmap = docs[path].get("features", {})
        feats = active[path]
        enabled = {r["alias"] for r in rows if not r["spec"].get("optional", False)}
        requested = {}
        pending = list(feats); visited = set()
        while pending:
            feature = pending.pop()
            if feature in visited: continue
            visited.add(feature)
            if feature in fmap:
                tokens = fmap[feature]
            elif feature in by_alias and any(r["spec"].get("optional", False) for r in by_alias[feature]):
                suppressed = any("dep:" + feature in items for items in fmap.values())
                if suppressed: raise ValueError("suppressed implicit dependency feature " + path + ":" + feature)
                tokens = ["dep:" + feature]
            elif feature == "default":
                tokens = []
            else:
                raise ValueError("unknown local feature " + path + ":" + feature)
            for token in tokens:
                if token.startswith("dep:"):
                    alias = token[4:]
                    if alias not in by_alias: continue
                    enabled.add(alias)
                elif "/" in token:
                    alias, child_feature = token.split("/", 1)
                    weak = alias.endswith("?"); alias = alias.rstrip("?")
                    if alias not in by_alias: continue
                    requested.setdefault(alias, []).append((child_feature, weak))
                    if not weak: enabled.add(alias)
                else:
                    pending.append(token)
                    if token not in feats: feats.add(token); changed = True
        for row in rows:
            alias = row["alias"]; spec = row["spec"]
            if alias not in enabled: continue
            wanted = set(spec.get("features", []))
            wanted.update(name for name, weak in requested.get(alias, []) if not weak or alias in enabled)
            if spec.get("default-features", True): wanted.add("default")
            key = (path, row["kind"], row["target"], alias, row["child"] or "")
            edges[key] = dict(row, parent=path, requested_features=sorted(wanted))
            child = row["child"]
            if child:
                if child not in active:
                    active[child] = set(); changed = True
                prior = active[child]
                before = len(prior); prior.update(wanted)
                if len(prior) != before: changed = True
            else:
                name = spec.get("package", alias)
                item = external.setdefault(name, {"features":set(), "parents":set(), "specs":[]})
                item["features"].update(wanted); item["parents"].add(path)
                encoded = json.dumps(spec, sort_keys=True)
                if encoded not in item["specs"]: item["specs"].append(encoded)
    if missing: break

def shortest_to(target):
    todo = [(selected, [])]; seen = set()
    while todo:
        node, path = todo.pop(0)
        if node in seen: continue
        seen.add(node)
        if node == target: return path
        for row in edges.values():
            if row["parent"] == node and row["child"]:
                todo.append((row["child"], path + [{"from":node,"alias":row["alias"],"kind":row["kind"],"to":row["child"]}]))
    return None

pins = {}
for path, text in texts.items():
    raw = text.encode()
    pins[path] = {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest(),
                  "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
result = {
"schema":"hepta.linux-clock.static-manifest-closure.r0",
"source_commit":"f9357e12607725ac29e957b7dc683a20b9009025",
"selected_package":"codex-hepta-infer-worker-host",
"requested_features":["linux-cell-clock"], "default_features":False,
"platform":PLATFORM,
"scope":"Conservative manifest closure: root dev dependencies included; build and target feature contexts merged. Not Cargo metadata and not a registry transitive-feature proof.",
"Rust_calls":0, "build_script_calls":0, "HIA_calls":0, "native_calls":0,
"manifest_count":len(docs),"active_local_count":len(active),"iterations":iterations,
"missing_manifests":sorted(missing),
"active_local":{p:{"package":docs.get(p,{}).get("package",{}).get("name"),"features":sorted(v)} for p,v in sorted(active.items())},
"local_edges":sorted(edges.values(),key=lambda x:(x["parent"],x["kind"],x["target"],x["alias"])),
"external_direct":{k:{"features":sorted(v["features"]),"parents":sorted(v["parents"]),"specs":[json.loads(s) for s in v["specs"]]} for k,v in sorted(external.items())},
"hia_utility_path":shortest_to("codex-rs/utils/hia-native/Cargo.toml"),
"source_pins":pins,
}
out=ROOT/"STATIC_MANIFEST_CLOSURE_R0.json"
with out.open("xb") as f:
    f.write((json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode())
print(json.dumps({"active_local_count":len(active),"missing":sorted(missing),"hia":result["active_local"].get("codex-rs/utils/hia-native/Cargo.toml"),"v8_direct":[k for k in external if "v8" in k or "deno" in k],"bytes":out.stat().st_size}))

