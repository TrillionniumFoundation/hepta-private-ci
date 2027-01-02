"""Conservative reachability through the fixed Cargo.lock; no Cargo execution."""
import hashlib
import json
import pathlib
import tomllib

root=pathlib.Path(__file__).parent
raw=(root/"Cargo.lock.original").read_bytes()
assert len(raw)==423057 and hashlib.sha256(raw).hexdigest()=="4eb8cbb2839eca79d043e7d7b283115122a491fb25f1d13fbff915a2ff9b3b39"
lock=tomllib.loads(raw.decode())
manifest=json.loads((root/"STATIC_MANIFEST_CLOSURE_R0.json").read_text())
assert manifest["missing_manifests"]==[]
packages=lock["package"]
by_name={}
for i,p in enumerate(packages):by_name.setdefault(p["name"],[]).append(i)
roots=[]
for name in manifest["external_direct"]:
    assert name in by_name, ("missing locked external",name)
    roots.extend(by_name[name])
seen=set();queue=[(i,None) for i in roots];edges=[];parents={}
while queue:
    i,parent=queue.pop(0)
    if i in seen:continue
    seen.add(i);parents[i]=parent
    p=packages[i]
    for dep in p.get("dependencies",[]):
        words=dep.split(" ",2);name=words[0]
        candidates=by_name.get(name,[])
        if len(words)>1 and words[1] and words[1][0].isdigit():
            candidates=[j for j in candidates if packages[j]["version"]==words[1]]
        if len(words)>2:
            source=words[2].removeprefix("(").removesuffix(")")
            candidates=[j for j in candidates if packages[j].get("source")==source]
        assert candidates,("unresolved lock dependency",p["name"],dep)
        for j in candidates:
            edges.append([i,j]);queue.append((j,i))
def chain(i):
    out=[]
    while i is not None:
        p=packages[i];out.append({"name":p["name"],"version":p["version"],"source":p.get("source")})
        i=parents[i]
    return list(reversed(out))
markers=sorted({i for i in seen if any(s in packages[i]["name"].lower() for s in ("v8","deno","hia-native"))})
result={
"schema":"hepta.linux-clock.static-lock-upper-closure.r0",
"scope":"All locked versions of each manifest-active external dependency; all its locked dependency edges retained without target or feature pruning. This is an upper approximation, not actual Cargo metadata.",
"source_commit":manifest["source_commit"],
"Cargo_lock":{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},
"all_lock_packages":len(packages),"manifest_active_external_names":len(manifest["external_direct"]),
"reachable_lock_packages":len(seen),"reachable_dependency_edges":len(edges),
"markers":[{"name":packages[i]["name"],"version":packages[i]["version"],"chain":chain(i)} for i in markers],
"packages":[{"index":i,**packages[i]} for i in sorted(seen)],
"selected_manifest_features":manifest["active_local"]["codex-rs/hepta-infer-worker-host/Cargo.toml"]["features"],
"Rust_or_build_script_or_HIA_or_model_execution":0}
out=root/"STATIC_LOCK_UPPER_CLOSURE_R0.json"
with out.open("xb") as f:f.write((json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode())
print(json.dumps({k:result[k] for k in ("all_lock_packages","manifest_active_external_names","reachable_lock_packages","reachable_dependency_edges","markers","selected_manifest_features")}))

