"""Resolve source nominal identities from explicit Rust module/import routes.
This finite reader is conservative: unsupported or ambiguous routes are not
authority evidence. It does not compile Rust or grant runtime authority.
"""
from __future__ import annotations
import hashlib
import posixpath
import re
from pathlib import PurePosixPath

class NominalResolutionError(ValueError):
    pass

def _close(code, start, opening, closing):
    n=0
    for i in range(start,len(code)):
        if code[i]==opening:n+=1
        elif code[i]==closing:
            n-=1
            if n==0:return i
    raise NominalResolutionError("unbalanced nominal module")

def _parts(text):
    rows=[];start=0;level=0
    for i,c in enumerate(text):
        if c in "{<([":level+=1
        elif c in "}>)]":level-=1
        elif c=="," and level==0:
            rows.append(text[start:i].strip());start=i+1
    rows.append(text[start:].strip())
    return [x for x in rows if x]

def _uses(body,prefix=""):
    body=re.sub(r"\br#", "", body.strip())
    if not body:return []
    brace=body.find("{")
    if brace>=0:
        if not body.endswith("}"):raise NominalResolutionError("unsupported Rust use tree")
        base=prefix+body[:brace]
        return [v for part in _parts(body[brace+1:-1]) for v in _uses(part,base)]
    m=re.fullmatch(r"([\w:*]+)(?:\s+as\s+(\w+))?",body)
    if not m:raise NominalResolutionError("unsupported Rust use tree")
    path=prefix+m.group(1)
    if path.endswith("::self"):path=path[:-6]
    return [(m.group(2) or path.rsplit("::",1)[-1],path)]

def _type_path(raw):
    raw=re.sub(r"&\s*(?:'\w+\s*)?(?:mut\s+)?","",raw).strip()
    shared=re.fullmatch(r"(?:(?:std::)?(?:sync|rc)::)?(?:Arc|Rc)\s*<\s*([\w:]+)\s*>",raw)
    if shared:raw=shared.group(1)
    return raw if re.fullmatch(r"[\w:]+",raw) else None

class NominalSources(dict):
    pass


class NominalIndex:
    def __init__(self, sources, raw_sources=None, crate_names=None, *, fixture=False, all_sources=None, dependencies=None, binary_roots=None, editions=None):
        self.sources=sources
        self.raw=raw_sources or sources
        self.fixture=fixture
        self.dependencies=dependencies
        self.editions=editions or {}
        self._module_context_infos={}
        self.binary_roots=binary_roots or {}
        self.modules={}
        self.file_contexts={}
        self.declarations={}
        self.tokens={}
        self.names={}
        self.roots={}
        self.crate_dirs={}
        self._seen=set()
        self._resolved={}
        self._normal={}
        for path in sources:
            if path.endswith("/src/lib.rs") or path in {"lib.rs", "src/lib.rs"}:
                crate_dir=path[:-len("/src/lib.rs")] if path.endswith("/src/lib.rs") else ""
                root="@"+path
                self.crate_dirs[crate_dir]=root
                name=(crate_names or {}).get(crate_dir)
                if name:self.roots.setdefault(name,set()).add(root)
                self._scan(path,root,0,len(sources[path]),str(PurePosixPath(path).parent),root)
        for path, binding in self.binary_roots.items():
            if path not in sources:
                raise NominalResolutionError("missing declared binary source: " + path)
            root = "@" + path
            self.crate_dirs.setdefault(binding["directory"], root)
            self._scan(path, root, 0, len(sources[path]), str(PurePosixPath(path).parent), root)
        self.production_paths = frozenset(self.file_contexts)
        self.test_only_paths = frozenset()
        if all_sources is not None:
            # Compare two explicit module graphs. Only a file reachable with
            # test declarations and unreachable without them is test-only.
            full = object.__new__(NominalIndex)
            full.sources = all_sources
            full.editions = self.editions
            full.crate_dirs = self.crate_dirs
            full.raw = self.raw
            full.modules = {}
            full.file_contexts = {}
            full.declarations = {}
            full.names = {}
            full._seen = set()
            for path in sources:
                if path.endswith("/src/lib.rs") or path in {"lib.rs", "src/lib.rs"}:
                    root = "@" + path
                    full._scan(path, root, 0, len(all_sources[path]), str(PurePosixPath(path).parent), root)
            for path in self.binary_roots:
                root = "@" + path
                full._scan(path, root, 0, len(all_sources[path]), str(PurePosixPath(path).parent), root)
            self.test_only_paths = frozenset(full.file_contexts) - self.production_paths
        for path in sources:
            if path not in self.file_contexts:
                directory=self._crate_dir(path)
                root=self.crate_dirs.get(directory,"@"+path)
                module=root+"::@file:"+path
                self._scan(path,module,0,len(sources[path]),str(PurePosixPath(path).parent),root)
        for identity,name in self.names.items():
            self.tokens[identity]="Nominal_"+hashlib.sha256(identity.encode()).hexdigest()[:24]
        self._token_names={self.tokens[i]:name for i,name in self.names.items()}
        self._normal_words={}
        for path in sources:
            self._normal[path]=self._normalize_file(path)
            self._normal_words[path]=tuple(set(re.findall(r"\b[A-Za-z_]\w*\b", c)) for c in self._normal[path])

    def _crate_dir(self,path):
        options=[d for d in self.crate_dirs if not d or path.startswith(d+"/")]
        return max(options,key=len) if options else ""

    def _scan(self,path,module,start,end,base,root):
        key=(path,module,start,end)
        if key in self._seen:return
        self._seen.add(key)
        aggregate=self.modules.setdefault(module,{"root":root,"types":{},"aliases":{},"uses":{},"globs":[],"children":{},"path":path})
        # Each exact source registration has its own lexical imports. The
        # aggregate remains conservative for references from another module.
        info={"root":root,"types":{},"aliases":{},"uses":{},"globs":[],"children":{},"path":path}
        if not hasattr(self,"_module_context_infos"):
            self._module_context_infos={}
        self._module_context_infos[(path,module,start,end)]=info
        self.file_contexts.setdefault(path,[]).append((module,start,end))
        code=self.sources[path];raw=self.raw[path]
        level=0;cursor=start;last=start
        pattern=re.compile(r"\b(mod|use|struct|enum|trait|type)\s+")
        for hit in pattern.finditer(code,start,end):
            segment=code[cursor:hit.start()]
            level+=segment.count("{")-segment.count("}")
            cursor=hit.start()
            if level:continue
            kind=hit.group(1)
            if kind=="use":
                stop=code.find(";",hit.end(),end)
                if stop<0:raise NominalResolutionError("unterminated use")
                for alias,route in _uses(code[hit.end():stop]):
                    if (getattr(self,"editions",{}).get(self._crate_dir(path)) == "2015"
                            and route.split("::",1)[0] not in {"self","super","crate"}):
                        route="crate::"+route.lstrip(":")
                    if alias=="*":info["globs"].append(route[:-3] if route.endswith("::*") else route)
                    else:info["uses"].setdefault(alias,set()).add(route)
                continue
            name=re.match(r"(\w+)",code[hit.end():])
            if not name:continue
            name=name.group(1);after=hit.end()+len(name)
            if kind in {"struct","enum","trait"}:
                identity=module+"::"+name
                info["types"].setdefault(name,set()).add(identity)
                self.declarations.setdefault(name,set()).add(identity)
                self.names[identity]=name
                continue
            if kind=="type":
                stop=code.find(";",after,end)
                eq=code.find("=",after,stop)
                if eq>=0:
                    rhs=_type_path(code[eq+1:stop])
                    if rhs:info["aliases"].setdefault(name,set()).add(rhs)
                continue
            opening=after
            while opening<end and code[opening].isspace():opening+=1
            child=module+"::"+name
            info["children"].setdefault(name,set()).add(child)
            # Only the attribute group immediately preceding this module may
            # choose a source file; comments/literals cannot create an item.
            before=code[:hit.start()]
            anchor=max(before.rfind(";"),before.rfind("}"),before.rfind("{"))
            attributes=raw[anchor+1:hit.start()]
            explicit=[]
            for attribute in re.finditer(r'#\s*\[\s*path\s*=\s*"([^"\n]+)"\s*\]', attributes):
                offset=anchor+1+attribute.start()
                if re.match(r"#\s*\[\s*path\s*=", code[offset:]):
                    explicit.append(attribute.group(1))
            if len(set(explicit))>1:raise NominalResolutionError("ambiguous module path attribute")
            if opening<end and code[opening]=="{":
                close=_close(code,opening,"{","}")
                inline_directory = explicit[0] if explicit else name
                self._scan(path,child,opening+1,close,str(PurePosixPath(base)/inline_directory),root)
                continue
            if opening>=end or code[opening]!=";":continue
            if explicit:
                # A top-level path attribute is relative to this source file.
                # Inline scopes use their inherited module-directory base,
                # including a non-mod.rs file stem or explicit inline path.
                directory = str(PurePosixPath(path).parent) if start == 0 else base
                candidates=[str(PurePosixPath(directory)/explicit[0])]
            else:
                candidates=[str(PurePosixPath(base)/(name+".rs")),str(PurePosixPath(base)/name/"mod.rs")]
            candidates=[posixpath.normpath(p) for p in candidates if posixpath.normpath(p) in self.sources]
            if len(candidates)>1:raise NominalResolutionError("ambiguous Rust module files")
            if not candidates:continue
            sub=candidates[0]
            subbase=str(PurePosixPath(sub).parent) if PurePosixPath(sub).name=="mod.rs" else str(PurePosixPath(sub).with_suffix(""))
            if explicit:subbase=str(PurePosixPath(sub).parent)
            self._scan(sub,child,0,len(self.sources[sub]),subbase,root)
        for category in ("types","aliases","uses","children"):
            for name,values in info[category].items():
                aggregate[category].setdefault(name,set()).update(values)
        for route in info["globs"]:
            if route not in aggregate["globs"]:aggregate["globs"].append(route)

    def _external(self, parent, part):
        identity = parent + "::" + part
        if part and (part[0].isupper() or identity == "@external:tokio::time::timeout"):
            if identity not in self.tokens:
                token = "Foreign_" + hashlib.sha256(identity.encode()).hexdigest()[:24]
                self.names[identity] = part
                self.tokens[identity] = token
                if hasattr(self, "_token_names"):
                    self._token_names[token] = part
            return identity
        self.modules.setdefault(identity, {"root":parent.split("::",1)[0], "types":{}, "aliases":{}, "uses":{}, "globs":[], "children":{}, "path":"<external>"})
        return identity

    def resolve(self,module,route,seen=frozenset()):
        route=re.sub(r"\s+","",route).lstrip(":")
        key=(getattr(self,"_resolution_scope",None),module,route)
        if key in self._resolved:return self._resolved[key]
        if key in seen:return frozenset()
        seen=seen|{key}
        parts=route.split("::")
        if not parts:return frozenset()
        info=getattr(self,"_resolution_overrides",{}).get(module,self.modules.get(module))
        if info is None:return frozenset()
        first=parts[0];tail=parts[1:]
        if module.startswith("@external:"):
            values = {module}
            for part in parts:
                values = {self._external(value, part) for value in values if value in self.modules}
            return frozenset(values)
        if first=="crate":values={info["root"]}
        elif first=="self":values={module}
        elif first=="super":values={module.rsplit("::",1)[0]} if "::" in module else set()
        else:
            values=set(info["types"].get(first,()))
            values.update(info["children"].get(first,()))
            for value in info["aliases"].get(first,()):
                values.update(self.resolve(module,value,seen))
            for value in info["uses"].get(first,()):
                values.update(self.resolve(module,value,seen))
            if not values:
                for glob in info["globs"]:
                    for parent in self.resolve(module,glob,seen):
                        if parent in self.modules:
                            values.update(self.resolve(parent,first,seen))
            if not values and self.fixture and not tail:
                values.update(self.declarations.get(first,()))
            if not values:
                directory = self._crate_dir(info["path"])
                aliases = (self.dependencies or {}).get(directory, {})
                packages = aliases.get(first, set())
                binary = self.binary_roots.get(info["root"][1:])
                if binary is not None:
                    library_root = binary["library_aliases"].get(first)
                    if library_root in self.modules:
                        values.add(library_root)
                if self.dependencies is None and first in self.roots:
                    packages = {first}
                if first in {"std", "core", "alloc"}:
                    packages = {first}
                for package in packages:
                    if package in self.roots:
                        values.update(self.roots[package])
                    else:
                        external = "@external:" + package
                        self.modules.setdefault(external, {"root":external, "types":{}, "aliases":{}, "uses":{}, "globs":[], "children":{}, "path":"<external>"})
                        values.add(external)
        for part in tail:
            children=set()
            for value in values:
                if value in self.modules:
                    children.update(self.resolve(value,part,seen))
            values=children
        result=frozenset(values)
        self._resolved[key]=result
        return result

    def _normal_piece(self,module,piece):
        # Local imports are not hoisted into module scope. If a nested import
        # shadows a module spelling, leave that spelling unproved for this file.
        nested=set()
        level=0;cursor=0
        nested.update(_generic_names(piece))
        for declaration in re.finditer(r"\b(?:struct|enum|trait|type|mod)\s+(\w+)",piece):
            before=piece[:declaration.start()]
            if before.count("{")>before.count("}"):nested.add(declaration.group(1))
        for hit in re.finditer(r"\buse\s+([^;]+);",piece):
            part=piece[cursor:hit.start()]
            level+=part.count("{")-part.count("}")
            cursor=hit.start()
            if level:
                try:nested.update(alias for alias,_ in _uses(hit.group(1)))
                except NominalResolutionError:pass
        external_result_shadows = {
            name for name in nested
            if self.resolve(module,name) & {"@external:anyhow", "@external:anyhow::Result"}
        }
        def replace(hit):
            expression=hit.group()
            parts=expression.split("::")
            # Original source cannot forge the internal alias tag. It is
            # created below only after unique external name resolution.
            if parts[0] == "__ExternalAnyhowResult":
                return "__UnresolvedLocalStandard_" + "_".join(parts)
            if parts[0] in nested:
                # A local std/alloc/core alias is not the standard library.
                # Never leave this spelling available to wrapper recognition.
                if parts[0] in {"std", "alloc", "core", "Arc", "Rc", "Box",
                                "Option", "Result", "Vec", "tokio", "Mutex", "HashMap"} or parts[0] in external_result_shadows:
                    return "__UnresolvedLocalStandard_" + "_".join(parts)
                return expression
            for n in range(len(parts),0,-1):
                values=self.resolve(module,"::".join(parts[:n]))
                if len(values)==1:
                    value=next(iter(values))
                    if value in self.tokens:
                        shared = {
                            "@external:std::vec::Vec": "std::vec::Vec",
                            "@external:alloc::vec::Vec": "alloc::vec::Vec",
                            "@external:std::sync::Mutex": "std::sync::Mutex",
                            "@external:std::sync::MutexGuard": "std::sync::MutexGuard",
                            "@external:std::collections::HashMap": "std::collections::HashMap",
                            "@external:std::collections::hash_map::HashMap": "std::collections::HashMap",
                            "@external:tokio::sync::Mutex": "tokio::sync::Mutex",
                            "@external:tokio::sync::MutexGuard": "tokio::sync::MutexGuard",
                            "@external:std::sync::Arc": "std::sync::Arc",
                            "@external:std::rc::Rc": "std::rc::Rc",
                            "@external:std::boxed::Box": "std::boxed::Box",
                            "@external:alloc::sync::Arc": "alloc::sync::Arc",
                            "@external:alloc::rc::Rc": "alloc::rc::Rc",
                            "@external:alloc::boxed::Box": "alloc::boxed::Box",
                            "@external:std::option::Option": "std::option::Option",
                            "@external:core::option::Option": "core::option::Option",
                            "@external:std::result::Result": "std::result::Result",
                            "@external:core::result::Result": "core::result::Result",
                            "@external:std::io::Result": "std::io::Result",
                            "@external:anyhow::Result": "__ExternalAnyhowResult",
                        }
                        # Preserve the proved constructor identity, while
                        # canonical type wrappers retain their existing form.
                        token = (self.tokens[value] if value == "@external:std::sync::Arc"
                                 and parts[n:] == ["new"] else shared.get(value, self.tokens[value]))
                        return token+("::"+"::".join(parts[n:]) if n<len(parts) else "")
                if len(values)>1:return expression
            if expression == "Vec" and _implicit_vec_is_standard(self, module):
                return "std::vec::Vec"
            return expression
        return re.sub(r"\b[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*\b",replace,piece)


    def _normal_range(self,path,module,start,end,contexts):
        code=self.sources[path];chunks=[];cursor=start
        previous=getattr(self,"_resolution_overrides",{})
        previous_scope=getattr(self,"_resolution_scope",None)
        overrides=dict(previous)
        context=getattr(self,"_module_context_infos",{}).get((path,module,start,end))
        if context is not None:overrides[module]=context
        self._resolution_overrides=overrides
        self._resolution_scope=(path,module,start,end)
        try:
            children=[c for c in contexts if c[0].startswith(module+"::") and c[1]>=start and c[2]<=end]
            direct=[c for c in children if not any(d[1]<c[1] and d[2]>c[2] for d in children)]
            for child,a,b in sorted(direct,key=lambda x:x[1]):
                chunks.append(self._normal_piece(module,code[cursor:a]))
                chunks.append(self._normal_range(path,child,a,b,contexts))
                cursor=b
            chunks.append(self._normal_piece(module,code[cursor:end]))
            return "".join(chunks)
        finally:
            self._resolution_overrides=previous
            self._resolution_scope=previous_scope

    def _normalize_file(self,path):
        code=self.sources[path];contexts=self.file_contexts[path]
        outer=[c for c in contexts if c[1]==0 and c[2]==len(code)]
        return tuple(dict.fromkeys(self._normal_range(path,module,start,end,contexts) for module,start,end in outer))

    def unproved_derive_paths(self):
        cached = getattr(self, "_unproved_derive_paths", None)
        if cached is not None:
            return cached
        roots = set()
        for path, code in self.sources.items():
            if re.search(r"#\s*!?\s*\[\s*(?:macro_use|no_implicit_prelude)\b", code):
                for module, _, _ in self.file_contexts.get(path, ()):
                    roots.add(self.modules[module]["root"])
        result = frozenset(
            path for path, contexts in self.file_contexts.items()
            if any(self.modules[module]["root"] in roots for module, _, _ in contexts)
        )
        self._unproved_derive_paths = result
        return result

    def target_view(self,target,definition_paths):
        identities=set()
        for path in definition_paths:
            if path not in self.file_contexts:raise NominalResolutionError("missing authority definition context: "+path)
            for module,start,end in self.file_contexts[path]:
                resolved = {x for x in self.resolve(module,target) if x in self.tokens}
                if not resolved:
                    # An impl can name the declared type through a full path
                    # without importing that type's basename into this file.
                    piece = self.sources[path][start:end]
                    impl = re.compile(r"\bimpl(?:\s*<[^{}]*>)?\s+(?:[\w:]+(?:\s*<[^{}]*>)?\s+for\s+)?([\w:]+)(?:\s*<[^{}]*>)?\s*\{")
                    for declaration in impl.finditer(piece):
                        prefix = piece[:declaration.start()]
                        if prefix.count("{") != prefix.count("}"):
                            continue
                        route = declaration.group(1)
                        # An impl may use a local explicit alias (Host).
                        # Resolve it before inspecting the declared type name.
                        resolved.update(x for x in self.resolve(module,route)
                                        if x in self.tokens and self.names[x] == target)
                    if len(resolved) > 1:
                        raise NominalResolutionError("ambiguous authority impl self-type: " + target)
                identities.update(resolved)
        if not identities:raise NominalResolutionError("authority nominal definition is unresolved: "+target)
        tokens={self.tokens[x] for x in identities}
        replacement=re.compile(r"\b(?:"+"|".join(sorted(map(re.escape,tokens)))+r")\b")
        result=NominalSources()
        result.word_sets={}
        result.unproved_derive_paths = set()
        unproved = self.unproved_derive_paths()
        variants={}
        for path,codes in self._normal.items():
            values=tuple(replacement.sub("AuthorityTarget",c) if not tokens.isdisjoint(words) else c for c,words in zip(codes,self._normal_words[path]))
            variants[path]=values
            for i,(c,words) in enumerate(zip(values,self._normal_words[path])):
                key=path+"#nominal"+str(i);result[key]=c
                if path in unproved:
                    result.unproved_derive_paths.add(key)
                result.word_sets[key]=(words-tokens)|{"AuthorityTarget"} if not tokens.isdisjoint(words) else words
        return result,variants,sorted(identities)

    def original_name(self,token):
        return self._token_names.get(token,token)

def cargo_binary_roots(documents, sources):
    """Read only declared Cargo binaries and conventional enabled autobin paths."""
    result = {}
    for directory, data in documents.items():
        package = data.get("package")
        if not isinstance(package, dict):
            continue
        prefix = directory + "/" if directory else ""
        library = data.get("lib", {})
        library_path = prefix + library.get("path", "src/lib.rs")
        library_name = library.get("name", package.get("name"))
        aliases = ({str(library_name).replace("-", "_"): "@" + library_path}
                   if library_path in sources and isinstance(library_name, str) else {})
        paths = set()
        for item in data.get("bin", []):
            path = item.get("path")
            if isinstance(path, str):
                paths.add(prefix + path)
        if package.get("autobins", True) is not False:
            paths.add(prefix + "src/main.rs")
            bin_prefix = prefix + "src/bin/"
            for path in sources:
                if path.startswith(bin_prefix):
                    rest = path[len(bin_prefix):]
                    if "/" not in rest and rest.endswith(".rs"):
                        paths.add(path)
                    elif rest.count("/") == 1 and rest.endswith("/main.rs"):
                        paths.add(path)
        for path in paths:
            if path in sources:
                result[path] = {"directory": directory, "library_aliases": aliases}
    return result

def cargo_dependency_routes(documents):
    """Resolve explicit Cargo dependency aliases from frozen manifests."""
    result = {}
    for directory, data in documents.items():
        workspaces = [parent for parent, doc in documents.items()
                      if "workspace" in doc and (directory == parent or directory.startswith(parent + "/"))]
        workspace = documents[max(workspaces, key=len)].get("workspace", {}).get("dependencies", {}) if workspaces else {}
        groups = [data.get(key, {}) for key in ("dependencies", "dev-dependencies", "build-dependencies")]
        for target in data.get("target", {}).values():
            groups.extend(target.get(key, {}) for key in ("dependencies", "dev-dependencies", "build-dependencies"))
        aliases = {}
        for group in groups:
            for alias, spec in group.items():
                value = spec
                if isinstance(spec, dict) and spec.get("workspace") is True:
                    value = workspace.get(alias)
                    if value is None:
                        raise NominalResolutionError("missing workspace dependency: " + alias)
                package = value.get("package", alias) if isinstance(value, dict) else alias
                aliases.setdefault(alias.replace("-", "_"), set()).add(package.replace("-", "_"))
        result[directory] = aliases
    return result

def _generic_names(piece):
    names = set()
    for declaration in re.finditer(r"\b(?:fn\s+\w+|impl|struct\s+\w+|enum\s+\w+|trait\s+\w+)\s*<", piece):
        depth = 1
        end = declaration.end()
        while end < len(piece) and depth:
            char = piece[end]
            if char == "<": depth += 1
            elif char == ">" and piece[end-1] != "-": depth -= 1
            end += 1
        if depth:
            raise NominalResolutionError("unbalanced generic parameter declaration")
        for parameter in _parts(piece[declaration.end():end-1]):
            name = re.match(r"(?:const\s+)?([A-Za-z_]\w*)\s*(?::|=|$)", parameter)
            if name:
                names.add(name.group(1))
    return names

def _implicit_vec_is_standard(model, module, seen=frozenset()):
    """Use the language Vec prelude only after all local import routes close."""
    if module in seen: return True
    info = model.modules.get(module)
    if info is None or module.startswith("@external:") or len(seen) > 32: return False
    if any("Vec" in info.get(kind, {}) for kind in ("types", "aliases", "uses", "children")):
        return False
    raw = model.sources.get(info["path"], "")
    root = model.modules.get(info["root"], {})
    root_raw = model.sources.get(root.get("path", ""), "")
    if re.search(r"#\s*!?\s*\[\s*(?:no_implicit_prelude|macro_use)\b|\bmacro_rules\s*!|\binclude\s*!", raw + root_raw):
        return False
    for route in info.get("globs", ()):
        parents = model.resolve(module, route)
        if not parents or not all(_implicit_vec_is_standard(model, parent, seen | {module}) for parent in parents):
            return False
    return True

_COMPACT_RETAINED_SOURCE_CONTEXT_V1 = {"profile":"compact_source16d_v1","crate_directory":"codex-rs/hepta-compact-engine","profile_directory":"codex-rs/hepta-compact-engine/src/source16d_v1","historical_directory":"__caller_history__/compact_source16d_v1","source_commit":"16d1daa65192b152b232d3536f0a87d1fea7b11f","whole_inverses":[{"path":"codex-rs/hepta-compact-engine/src/source16d_v1/mod.rs","source_path":"codex-rs/hepta-compact-engine/src/lib.rs","source_blob":"cb21be95d0d798fe6a5ab925f9f3ff6bd9cccc96","source_sha256":"98f072777b6fb9ce5ad5253fb390771265aa3deb1b8cc7202e79c3128df10bea","live_sha256":"7427c10cb31e589192d5876085ba9c98aa0f085bec72850d1a022393c2f1501a","patches":[{"start":737,"before":"","after":"pub use codex_hepta_cognitive_types::lane_c::CompactCheckpointV1;\n"},{"start":872,"before":"pub use codex_hepta_cognitive_types::lane_c::source16d_checkpoint::CompactCheckpointV1;\n","after":""}]},{"path":"codex-rs/hepta-compact-engine/src/source16d_v1/publication.rs","source_path":"codex-rs/hepta-compact-engine/src/publication.rs","source_blob":"233b0f04dffa84d40dabc8007e72767dac454b09","source_sha256":"92a0122e20f5e12e8d714bd723d5ea5e750b05320394146139a95c72f0dd1e82","live_sha256":"3e3c5bf7e3fb02a69d3c6cdfb070729cda695cf7f46cf8792055952e161866cf","patches":[{"start":604,"before":"use crate::source16d_v1::CompactionInputRecordV2;\nuse crate::source16d_v1::CompactionPolicyV2;\nuse crate::source16d_v1::CompactionQualificationV2;\nuse crate::source16d_v1::CompactionSemanticPayloadV2;\nuse crate::source16d_v1::CompactionTrustRoleV1;\nuse crate::source16d_v1::QualifiedCandidateBuildRequestV1;\nuse crate::source16d_v1::QualifiedCompactionCandidateV2;\nuse crate::source16d_v1::SignedCompactionEvaluationReceiptV1;\nuse crate::source16d_v1::SignedRetentionSelectionReceiptV1;\nuse crate::source16d_v1::SignedSemanticGenerationReceiptV1;\nuse crate::source16d_v1::TrustedCompactionEvaluatorV1;\nuse crate::source16d_v1::TrustedCompactionProofRequestV1;\nuse crate::source16d_v1::TrustedCompactionProofV1;\nuse crate::source16d_v1::TrustedRetentionSelectorV1;\nuse crate::source16d_v1::TrustedSemanticGeneratorV1;\nuse crate::source16d_v1::TrustedTokenizerV1;\nuse crate::source16d_v1::archive_codec::Decoder;\nuse crate::source16d_v1::archive_codec::Encoder;\nuse crate::source16d_v1::archive_codec::Wire;\nuse crate::source16d_v1::archive_codec::WireError;\nuse crate::source16d_v1::archive_codec::wire_struct;\nuse crate::source16d_v1::compaction_input_manifest_digest;\nuse crate::source16d_v1::trust_registry::CompactionAdmissionErrorV1;\nuse crate::source16d_v1::trust_registry::CompactionTrustedPrincipalV1;\nuse crate::source16d_v1::trust_registry::VerifiedCompactionTrustRegistryV1;\n","after":"use crate::CompactionInputRecordV2;\nuse crate::CompactionPolicyV2;\nuse crate::CompactionQualificationV2;\nuse crate::CompactionSemanticPayloadV2;\nuse crate::CompactionTrustRoleV1;\nuse crate::QualifiedCandidateBuildRequestV1;\nuse crate::QualifiedCompactionCandidateV2;\nuse crate::SignedCompactionEvaluationReceiptV1;\nuse crate::SignedRetentionSelectionReceiptV1;\nuse crate::SignedSemanticGenerationReceiptV1;\nuse crate::TrustedCompactionEvaluatorV1;\nuse crate::TrustedCompactionProofRequestV1;\nuse crate::TrustedCompactionProofV1;\nuse crate::TrustedRetentionSelectorV1;\nuse crate::TrustedSemanticGeneratorV1;\nuse crate::TrustedTokenizerV1;\nuse crate::archive_codec::Decoder;\nuse crate::archive_codec::Encoder;\nuse crate::archive_codec::Wire;\nuse crate::archive_codec::WireError;\nuse crate::archive_codec::wire_struct;\nuse crate::compaction_input_manifest_digest;\nuse crate::trust_registry::CompactionAdmissionErrorV1;\nuse crate::trust_registry::CompactionTrustedPrincipalV1;\nuse crate::trust_registry::VerifiedCompactionTrustRegistryV1;\n"},{"start":9306,"before":"        if payload.payload.len() > crate::source16d_v1::MAX_QUALIFIED_COMPACTION_BYTES as usize\n","after":"        if payload.payload.len() > crate::MAX_QUALIFIED_COMPACTION_BYTES as usize\n"},{"start":11347,"before":"        if request.evidence.inputs.len() > crate::source16d_v1::MAX_QUALIFIED_COMPACTION_INPUTS {\n","after":"        if request.evidence.inputs.len() > crate::MAX_QUALIFIED_COMPACTION_INPUTS {\n"},{"start":14305,"before":"        let candidate =\n            crate::source16d_v1::build_qualified_candidate(QualifiedCandidateBuildRequestV1 {\n                source_snapshot: request.source_snapshot.clone(),\n                source_memory_snapshot: &request.source_memory_snapshot,\n                generation: request.generation,\n                predecessor_checkpoint_digest: request.predecessor_checkpoint_digest,\n                policy: &evidence.policy,\n                semantic_payload: &evidence.semantic_payload,\n                selector: &trusted_selector,\n                selection_receipt: selection,\n                generator: &trusted_generator,\n                generation_receipt: generation,\n                tokenizer: &trusted_tokenizer,\n                inputs: evidence.inputs.clone(),\n                verification_time_unix_seconds: accepted_at_unix_seconds,\n            })\n            .map_err(|e| CompactionAdmissionErrorV1::Trust(e.to_string()))?;\n        let proof = crate::source16d_v1::prove_compaction(TrustedCompactionProofRequestV1 {\n","after":"        let candidate = crate::build_qualified_candidate(QualifiedCandidateBuildRequestV1 {\n            source_snapshot: request.source_snapshot.clone(),\n            source_memory_snapshot: &request.source_memory_snapshot,\n            generation: request.generation,\n            predecessor_checkpoint_digest: request.predecessor_checkpoint_digest,\n            policy: &evidence.policy,\n            semantic_payload: &evidence.semantic_payload,\n            selector: &trusted_selector,\n            selection_receipt: selection,\n            generator: &trusted_generator,\n            generation_receipt: generation,\n            tokenizer: &trusted_tokenizer,\n            inputs: evidence.inputs.clone(),\n            verification_time_unix_seconds: accepted_at_unix_seconds,\n        })\n        .map_err(|e| CompactionAdmissionErrorV1::Trust(e.to_string()))?;\n        let proof = crate::prove_compaction(TrustedCompactionProofRequestV1 {\n"},{"start":18590,"before":"        if payload.len() > crate::source16d_v1::MAX_QUALIFIED_COMPACTION_BYTES as usize {\n","after":"        if payload.len() > crate::MAX_QUALIFIED_COMPACTION_BYTES as usize {\n"}]},{"path":"codex-rs/hepta-compact-engine/src/source16d_v1/qualified.rs","source_path":"codex-rs/hepta-compact-engine/src/qualified.rs","source_blob":"a5a5e58da2dd1e8fa0630fe69e253c831e06d1b5","source_sha256":"7eeb46d1ec89b0fa8cafdc7ecf438a2238a58ba20d2ea86c6c437f2e9f4321c5","live_sha256":"54bc18bb04c177c196775631bc633a410eb6e62dca084a4d511428b38fc1aaab","patches":[{"start":808,"before":"","after":"use codex_hepta_cognitive_types::lane_c::CompactCheckpointV1;\n"},{"start":996,"before":"use codex_hepta_cognitive_types::lane_c::source16d_checkpoint::CompactCheckpointV1;\n","after":""},{"start":2165,"before":"#[cfg(test)]\n","after":""},{"start":27116,"before":"    #[cfg(test)]\n","after":""}]},{"path":"codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator.rs","source_path":"codex-rs/hepta-compact-engine/src/fenced_coordinator.rs","source_blob":"f3716f4b81c569f1996156da683f1e9942b60429","source_sha256":"fe89cc9fb5c165d83d3e4c4eea0b1a978fdec9acd04b97809d314e3162bf7f8c","live_sha256":"a93d73f94959f277c95f3be308aedccabe23a6bb5e6fb4b2b2670a3cc126d0e1","patches":[{"start":298,"before":"use crate::source16d_v1::owner_fence::OwnerWriteFenceV2;\n","after":"use crate::owner_fence::OwnerWriteFenceV2;\n"},{"start":356,"before":"use crate::source16d_v1::CompactionTrustRoleV1;\nuse crate::source16d_v1::VerifiedCompactionPublicationV1;\nuse crate::source16d_v1::VerifiedCompactionTrustRegistryV1;\nuse crate::source16d_v1::coordinator::CompactionCoordinatorErrorV2;\nuse crate::source16d_v1::coordinator::CompactionPublicationReceiptV2;\nuse crate::source16d_v1::coordinator::MemoryCheckpointCoordinatorV2 as CoreCoordinator;\nuse crate::source16d_v1::coordinator::VerifiedCompactionSelectionV2;\nuse crate::source16d_v1::durable::DurableCompactionError;\nuse crate::source16d_v1::durable::DurableCompactionOutboxEventV1;\n","after":"use crate::CompactionTrustRoleV1;\nuse crate::VerifiedCompactionPublicationV1;\nuse crate::VerifiedCompactionTrustRegistryV1;\nuse crate::coordinator::CompactionCoordinatorErrorV2;\nuse crate::coordinator::CompactionPublicationReceiptV2;\nuse crate::coordinator::MemoryCheckpointCoordinatorV2 as CoreCoordinator;\nuse crate::coordinator::VerifiedCompactionSelectionV2;\nuse crate::durable::DurableCompactionError;\nuse crate::durable::DurableCompactionOutboxEventV1;\n"},{"start":6829,"before":"    #[cfg(test)]\n","after":""},{"start":43471,"before":"\n#[cfg(test)]\nmod private_single_manifest_tests {\n    use super::*;\n\n    #[tokio::test]\n    async fn original_single_manifest_open_rejects_expired_lease_without_database() {\n        let temp = tempfile::TempDir::new().expect(\"temp dir\");\n        let path = temp.path().join(\"no-expired-lease.db\");\n        let database_url = format!(\"sqlite://{}\", path.display());\n        let key = ed25519_dalek::SigningKey::from_bytes(&[101_u8; 32])\n            .verifying_key()\n            .to_bytes();\n        let result = MemoryCheckpointCoordinatorV2::open(\n            &database_url,\n            \"agent:private-open\",\n            key,\n            b\"[]\",\n            \"lease:private-open\",\n            1,\n            100,\n            100,\n        )\n        .await;\n        assert!(matches!(\n            result,\n            Err(CompactionCoordinatorErrorV2::Invalid(\n                \"owner lease requires a non-empty token, non-zero epoch and future expiry\"\n            ))\n        ));\n        assert!(!path.exists());\n    }\n}\n","after":""}]},{"path":"codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_final.rs","source_path":"codex-rs/hepta-compact-engine/src/fenced_coordinator_final.rs","source_blob":"4033e5949fbecfbba2b81cb76b3666463daf83df","source_sha256":"ff4a28e1734df3dca256340293d64226137c6360cecd5417fce4bfdc2cac3c5f","live_sha256":"7c185cd5f0ac784bfbe53a9d074544b11b08e2887c53de4f1f57865638b02f0e","patches":[{"start":597,"before":"use crate::source16d_v1::VerifiedCompactionPublicationV1;\nuse crate::source16d_v1::VerifiedCompactionTrustRegistryV1;\nuse crate::source16d_v1::coordinator::CompactionCoordinatorErrorV2;\nuse crate::source16d_v1::coordinator::CompactionPublicationReceiptV2;\nuse crate::source16d_v1::coordinator::VerifiedCompactionSelectionV2;\nuse crate::source16d_v1::durable::DurableCompactionError;\nuse crate::source16d_v1::durable::DurableCompactionOutboxEventV1;\n","after":"use crate::VerifiedCompactionPublicationV1;\nuse crate::VerifiedCompactionTrustRegistryV1;\nuse crate::coordinator::CompactionCoordinatorErrorV2;\nuse crate::coordinator::CompactionPublicationReceiptV2;\nuse crate::coordinator::VerifiedCompactionSelectionV2;\nuse crate::durable::DurableCompactionError;\nuse crate::durable::DurableCompactionOutboxEventV1;\n"}]},{"path":"codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_guarded.rs","source_path":"codex-rs/hepta-compact-engine/src/fenced_coordinator_guarded.rs","source_blob":"d1797864717d8b561837f518b328cab6f39ae14a","source_sha256":"30fd9c75cc9c9bb2b5d92bdece1fff8c71ff32e29358fd10d17d80e244e07dee","live_sha256":"f867e17530a5b5562a4f39239503d5c75b9b417d8550402a3424368d807de5c7","patches":[{"start":579,"before":"use crate::source16d_v1::VerifiedCompactionPublicationV1;\nuse crate::source16d_v1::coordinator::CompactionCoordinatorErrorV2;\nuse crate::source16d_v1::coordinator::CompactionPublicationReceiptV2;\nuse crate::source16d_v1::coordinator::VerifiedCompactionSelectionV2;\nuse crate::source16d_v1::durable::DurableCompactionError;\nuse crate::source16d_v1::durable::DurableCompactionOutboxEventV1;\n","after":"use crate::VerifiedCompactionPublicationV1;\nuse crate::coordinator::CompactionCoordinatorErrorV2;\nuse crate::coordinator::CompactionPublicationReceiptV2;\nuse crate::coordinator::VerifiedCompactionSelectionV2;\nuse crate::durable::DurableCompactionError;\nuse crate::durable::DurableCompactionOutboxEventV1;\n"},{"start":1685,"before":"    #[cfg(test)]\n","after":""},{"start":9931,"before":"\n#[cfg(test)]\nmod private_single_manifest_tests {\n    use super::*;\n\n    #[tokio::test]\n    async fn original_single_manifest_open_rejects_expired_lease_without_database() {\n        let temp = tempfile::TempDir::new().expect(\"temp dir\");\n        let path = temp.path().join(\"no-expired-lease.db\");\n        let database_url = format!(\"sqlite://{}\", path.display());\n        let key = ed25519_dalek::SigningKey::from_bytes(&[101_u8; 32])\n            .verifying_key()\n            .to_bytes();\n        let result = MemoryCheckpointCoordinatorV2::open(\n            &database_url,\n            \"agent:private-open\",\n            key,\n            b\"[]\",\n            \"lease:private-open\",\n            1,\n            100,\n            100,\n        )\n        .await;\n        assert!(matches!(\n            result,\n            Err(CompactionCoordinatorErrorV2::Invalid(\n                \"owner lease requires a non-empty token, non-zero epoch and future expiry\"\n            ))\n        ));\n        assert!(!path.exists());\n    }\n}\n","after":""}]}],"pins":{"codex-rs/hepta-compact-engine/src/source16d_v1/archive_codec.rs":"88cce790e06f3ac5ce86531a5f05977cd045bf897aa76fbbc398925d30e98f53","codex-rs/hepta-compact-engine/src/source16d_v1/coordinator.rs":"aa0001345085b02467ab5cc0f5cdca38bcdb390cea7cb35990c6f0db675d2154","codex-rs/hepta-compact-engine/src/source16d_v1/durable.rs":"9985c5bf634b48c30582a46299d2adaea1247f729be6fdbd1bef71545d22be3e","codex-rs/hepta-compact-engine/src/source16d_v1/durable_fence_tests.rs":"9ec67ae037bd71ba3b241af4d9b2884f421cff18a27f266406dfab2d821109ff","codex-rs/hepta-compact-engine/src/source16d_v1/durable_owner.rs":"1d815d03366d66c38bff591d3182ec50345af26a1e9f03b8c2750f156d16002e","codex-rs/hepta-compact-engine/src/source16d_v1/durable_tests.rs":"de523400aa00bcdf0c81fec7c819c36ef4df16a737ec9a0d9dfd47889552d683","codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator.rs":"a93d73f94959f277c95f3be308aedccabe23a6bb5e6fb4b2b2670a3cc126d0e1","codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_final.rs":"7c185cd5f0ac784bfbe53a9d074544b11b08e2887c53de4f1f57865638b02f0e","codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_guarded.rs":"f867e17530a5b5562a4f39239503d5c75b9b417d8550402a3424368d807de5c7","codex-rs/hepta-compact-engine/src/source16d_v1/mod.rs":"7427c10cb31e589192d5876085ba9c98aa0f085bec72850d1a022393c2f1501a","codex-rs/hepta-compact-engine/src/source16d_v1/owner_fence.rs":"8394e97b52d1388faf3efceef7780a3b558179faa0aa2b4c1b01a3a2f35d2a2c","codex-rs/hepta-compact-engine/src/source16d_v1/product_e2e_tests.rs":"412d470fbd56087f4365e5b81a7d4d721312336ffa6c72c81e731a83f970c72b","codex-rs/hepta-compact-engine/src/source16d_v1/product_owner_contract_tests.rs":"85f79fdd267db7686996bfe3544ea4a73ef1a652734c1828330de4b2876a603e","codex-rs/hepta-compact-engine/src/source16d_v1/publication.rs":"3e3c5bf7e3fb02a69d3c6cdfb070729cda695cf7f46cf8792055952e161866cf","codex-rs/hepta-compact-engine/src/source16d_v1/qualified.rs":"54bc18bb04c177c196775631bc633a410eb6e62dca084a4d511428b38fc1aaab","codex-rs/hepta-compact-engine/src/source16d_v1/qualified_contract_tests.rs":"4e112aa7ffb000519d0d6d3cf513da622b4bf88c377925a371f1e11ef5caaadd","codex-rs/hepta-compact-engine/src/source16d_v1/qualified_tests.rs":"a1901bde4783738594a27b4e8de63dd61d2812f6f09aee19d69070b172b291c4","codex-rs/hepta-compact-engine/src/source16d_v1/trust.rs":"39ca6747419d44c1df1a622b73d15da93e7c8eaba384ac405d4649cd289f115d","codex-rs/hepta-compact-engine/src/source16d_v1/trust_registry.rs":"c539836d36f03ed1bbaf99058a0060e04f0901ff770e180c6303856b41c68711","codex-rs/hepta-compact-engine/src/source16d_v1/trust_tests.rs":"b56f1a423aa72096d05e18d4dce89ad2e96d9e744747cd6305bff08fc00197f1","codex-rs/hepta-compact-engine/src/lib.rs":"560f07aa73c1ee798b3fe8d5603bc85c7546e06304a7815afca5508ddaf001c9","codex-rs/hepta-compact-engine/Cargo.toml":"c2a71b2bc1add727788b9528332984a207373b056739f2e32be7796b53938567","codex-rs/hepta-cognitive-types/src/lib.rs":"081021dad038d44db133d73079ce078d362567ce3204516b1a2823b46c8dee79","codex-rs/hepta-cognitive-types/src/lane_c.rs":"31f50d4ee4a533ea8ad2ec2b59193d2d9594bcb31a87eb856279a694e2290623","codex-rs/hepta-cognitive-types/src/lane_c_source16d_checkpoint.rs":"3c3eef7e185b26f07c46a3290e3eaecbc4262a214953b4c53ef1f51ce3d68182","codex-rs/hepta-cognitive-types/Cargo.toml":"0e9e57d101a570f25ad6b2b3465991ac47d5d3b71c78bf46c4c36517b62bb548"},"retained":{"codex-rs/hepta-compact-engine/src/publication.rs":"codex-rs/hepta-compact-engine/src/source16d_v1/publication.rs","codex-rs/hepta-compact-engine/src/fenced_coordinator.rs":"codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator.rs","codex-rs/hepta-compact-engine/src/fenced_coordinator_final.rs":"codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_final.rs","codex-rs/hepta-compact-engine/src/fenced_coordinator_guarded.rs":"codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_guarded.rs"},"registered_edges":[["codex-rs/hepta-compact-engine/src/lib.rs","source16d_v1","codex-rs/hepta-compact-engine/src/source16d_v1/mod.rs"],["codex-rs/hepta-compact-engine/src/source16d_v1/mod.rs","fenced_coordinator","codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_final.rs"],["codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_final.rs","guarded","codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_guarded.rs"],["codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator_guarded.rs","original","codex-rs/hepta-compact-engine/src/source16d_v1/fenced_coordinator.rs"]],"checkpoint_nominal_replacement":["codex_hepta_cognitive_types::lane_c::CompactCheckpointV1","codex_hepta_cognitive_types::lane_c::source16d_checkpoint::CompactCheckpointV1"],"live_namespace":"crate::source16d_v1::","pin_successors":{"codex-rs/hepta-cognitive-types/src/lib.rs":{"path":"codex-rs/hepta-cognitive-types/src/lib.rs","source_path":"codex-rs/hepta-cognitive-types/src/lib.rs","source_blob":"4e04513cbe257336ff45a5274ad6540840019f08","source_sha256":"081021dad038d44db133d73079ce078d362567ce3204516b1a2823b46c8dee79","live_sha256":"9a8288d853d36523327ee2fba08c73ebafd15b98e9c6556da1ffcf768aa44246","patches":[{"start":1836,"before":"pub use memory_cell_projection::MemoryCellResourceUsageV1;\n","after":""}]}}}

def _historical_context_error(reason):
    raise NominalResolutionError("unresolved retained historical context: "+reason)

def _checked_history_inverse(code,record):
    """Reconstruct a complete original object from exact finite edits."""
    if hashlib.sha256(code.encode()).hexdigest()!=record["live_sha256"]:
        _historical_context_error("live source drift: "+record["path"])
    last=len(code)
    for patch in reversed(record["patches"]):
        start=patch["start"];old=patch["before"]
        if not isinstance(start,int) or start<0 or start+len(old)>last or code[start:start+len(old)]!=old:
            _historical_context_error("inverse span mismatch: "+record["path"])
        code=code[:start]+patch["after"]+code[start+len(old):]
        last=start
    encoded=code.encode()
    object_bytes=b"blob "+str(len(encoded)).encode()+b"\0"+encoded
    if (hashlib.sha256(encoded).hexdigest()!=record["source_sha256"]
            or hashlib.sha1(object_bytes).hexdigest()!=record["source_blob"]):
        _historical_context_error("original source object mismatch: "+record["source_path"])
    return code

def checked_retained_history(root,raw_sources,spec=None):
    """Validate the finite retained Source family using repository bytes only."""
    spec=_COMPACT_RETAINED_SOURCE_CONTEXT_V1 if spec is None else spec
    retained=spec["retained"]
    present=set(retained)&set(raw_sources)
    if not present:return None
    if present!=set(retained):
        _historical_context_error("incomplete retained source family")
    for path,expected in spec["pins"].items():
        relative=PurePosixPath(path)
        if relative.is_absolute() or ".." in relative.parts:
            _historical_context_error("non-repository source pin")
        try:code=raw_sources[path] if path in raw_sources else (root/path).read_text(encoding="utf-8")
        except (OSError,UnicodeError):
            _historical_context_error("missing pinned source: "+path)
        if hashlib.sha256(code.encode()).hexdigest()!=expected:
            successor=spec.get("pin_successors",{}).get(path)
            if (not isinstance(successor,dict) or successor.get("path")!=path
                    or successor.get("source_path")!=path
                    or successor.get("source_sha256")!=expected):
                _historical_context_error("pinned source drift: "+path)
            _checked_history_inverse(code,successor)
    originals={}
    records={}
    for record in spec["whole_inverses"]:
        path=record["path"]
        if path in originals or path not in raw_sources:
            _historical_context_error("missing or duplicate source carrier: "+path)
        originals[path]=_checked_history_inverse(raw_sources[path],record)
        records[path]=record
    for old,new in retained.items():
        if new not in originals or raw_sources[old]!=originals[new]:
            _historical_context_error("retained original differs: "+old)
    profile=spec["profile_directory"]+"/"
    virtual_base=spec["historical_directory"]+"/src/"
    virtual={}
    live_to_virtual={}
    for path in sorted(spec["pins"]):
        if not path.startswith(profile) or not path.endswith(".rs"):continue
        relative=path[len(profile):]
        if relative=="mod.rs":relative="lib.rs"
        destination=virtual_base+relative
        if destination in raw_sources or destination in virtual:
            _historical_context_error("ambiguous virtual historical path")
        code=originals.get(path,raw_sources.get(path))
        if code is None:_historical_context_error("missing historical module source")
        code=code.replace(spec["live_namespace"],"crate::")
        old,new=spec["checkpoint_nominal_replacement"]
        code=code.replace(old,new)
        virtual[destination]=code
        live_to_virtual[path]=destination
    root_path=virtual_base+"lib.rs"
    if root_path not in virtual:
        _historical_context_error("missing complete historical root")
    aliases={old:live_to_virtual[new]for old,new in retained.items()}
    observations=[{
        "path":old,"classification":"historical-retained-Source","liveCarrier":False,
        "sourceCommit":spec["source_commit"],"sourceBlob":records[new]["source_blob"],
        "sourceSha256":records[new]["source_sha256"],"registeredSuccessor":new,
        "isolatedNominalRoot":root_path
    }for old,new in retained.items()]
    return {"virtual_raw":virtual,"aliases":aliases,"observations":observations,
            "registered_edges":spec["registered_edges"],"crate_directory":spec["crate_directory"],
            "historical_directory":spec["historical_directory"],"virtual_root":root_path}

def attach_retained_history(model,history):
    """Keep all retained census paths in an isolated historical nominal domain."""
    model.historical_contexts=[]
    if history is None:return
    for parent,name,target in history["registered_edges"]:
        parents=model.file_contexts.get(parent,())
        actual=[module for module,start,end in parents if start==0 and parent in model.production_paths]
        if len(actual)!=1:
            _historical_context_error("ambiguous live parent registration: "+parent)
        children=model.modules[actual[0]]["children"].get(name,set())
        targets={module for module,start,end in model.file_contexts.get(target,())
                 if start==0 and target in model.production_paths}
        if len(children)!=1 or children!=targets:
            _historical_context_error("live module registration mismatch: "+target)
    historical_root="@"+history["virtual_root"]
    for old,virtual in history["aliases"].items():
        if old in model.production_paths:
            _historical_context_error("retained path became a live module: "+old)
        contexts=model.file_contexts.get(virtual,())
        if len(contexts)!=1 or not contexts[0][0].startswith(historical_root+"::"):
            _historical_context_error("missing isolated historical module: "+old)
        model.file_contexts[old]=list(contexts)
        model._normal[old]=model._normal[virtual]
        model._normal_words[old]=model._normal_words[virtual]
    model.historical_contexts=history["observations"]
