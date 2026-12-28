"""Read each distinct source object once and verify its hash before keyword analysis."""
from collections import Counter,defaultdict
from pathlib import Path
from hashlib import sha256
import json
import sys
import subprocess
import tempfile
from lineage import GIT, SOURCE, SYMBOLS, index, verify

EXTRA = (".c",".cc",".cpp",".h",".hpp",".cxx",".cu",".cuh",".m",".mm",".swift",".ino",
         ".js",".jsx",".mjs",".cjs",".ts",".tsx",".vue",".svelte",".go",".java",".kt",".scala",
         ".cs",".fs",".rb",".pl",".r",".f90",".jl",".lua",".hs",".sol",".zig",".sh",".bash",
         ".cmd",".bat",".ps1",".zsh",".fish",".sql",".proto",".wat",".wgsl",".glsl",".metal",
         ".cl",".asm",".s",".rs.bak",".rs.in",".pyi",".pyx",".ipynb",".bzl",".bazel",
         ".md",".rst",".tex",".org",".toml",".yaml",".yml")
SPECIAL = {"makefile","dockerfile","justfile","cmakelists.txt","build","workspace"}
TERMS = SYMBOLS + (b"select_output_portfolio_v1",b"covariance_positive_gain_weight",
         b"ControlledCellGenerationPortV2",b"execute_generation",b"SampledJointGeneratorV3",
         b"ModalityPortfolioSession",b"evaluate_candidates",b"cell_generation_control",
         b"OutputPortfolioContextV1",b"output_efficient_frontier_v1",b"encode_shared",
         b"generate_multimodal",b"multimodal_stem",b"delivery_critic",b"ndu_portfolio",
         b"correlated",b"Bellman",b"martingale",b"shared_encoder",b"first_passage",
         b"Merton",b"FBSDE",b"portfolio_qp",b"ndu-feedback-generation")
INTERSECTIONS = [
 ("select_output_portfolio_v1","ControlledCellGenerationPortV2"),
 ("select_output_portfolio_v1","ndu-modality-portfolio"),
 ("select_output_portfolio_v1","evaluate_recursive_utility"),
 ("multimodal_stem","evaluate_recursive_utility"),
 ("SampledJointGeneratorV3","delivery_critic"),
 ("SampledJointGeneratorV3","select_output_portfolio_v1"),
 ("SampledJointGeneratorV3","ndu-modality-portfolio"),
 ("HCSNQ001","SampledJointGeneratorV3"),
 ("shared_encoder","ndu-modality-portfolio"),
 ("controlled","first_passage")]


def maps(paths):
    out = defaultdict(list)
    for p,versions in paths.items():
        name = p.lower()
        if name.endswith(SOURCE+EXTRA) or name.rsplit("/",1)[-1] in SPECIAL:
            for key in versions:
                out[key].append(p)
    return out


def census(repo,paths):
    pathmap = maps(paths)
    source = {h for h,ps in pathmap.items() if any(p.lower().endswith(SOURCE) for p in ps)}
    with tempfile.TemporaryFile() as stream:
        stream.write(b"".join(oid.encode()+b"\n" for oid in sorted(pathmap)))
        stream.seek(0)
        found = defaultdict(set)
        sizes = Counter()
        exceptions = []
        files = set()
        with subprocess.Popen(GIT+[repo,"cat-file","--batch","--buffer"],stdin=stream,stdout=subprocess.PIPE) as pipe:
            for oid in sorted(pathmap):
                header = pipe.stdout.readline().split()
                if not header or header[0].decode()!=oid:
                    raise ValueError("misaligned batch")
                if header[1]==b"missing":
                    exceptions.append(oid)
                    continue
                if header[1]!=b"blob":
                    raise ValueError("not a blob")
                obj = pipe.stdout.read(int(header[2]))
                verify(oid,b"blob",obj)
                if pipe.stdout.read(1)!=b"\n":
                    raise EOFError
                files.add(oid)
                category = "source" if oid in source else "additional"
                sizes[category] += len(obj)
                for term in TERMS+(b"controlled",):
                    if term in obj:
                        found[term.decode()].add(oid)
        if pipe.wait():
            raise ValueError("cat-file failed")
    def digest(ids):
        return sha256("".join(h+"\n" for h in sorted(ids)).encode("ascii")).hexdigest()
    def counts(rows):
        return dict(source=len(rows & source),additional=len(rows-source))
    trace = json.loads(Path(__file__).with_name("lineage.json").read_text())
    variants = {}
    for p,d in trace["tracked"].items():
        s = set(d["variants"])
        variants[p] = dict(objects=len(s),verified=len(s&files),
            tokens={k:len(v&s) for k,v in sorted(found.items()) if v&s})
    return dict(verified=counts(files), total=counts(set(pathmap)), bytes=dict(sizes),
                paths=len({p for v in pathmap.values() for p in v}),missing_count=len(exceptions),
                all_sha256=digest(pathmap),read_sha256=digest(files),source_sha256=digest(source),
                tokens={k:counts(v) for k,v in sorted(found.items())},
                same_blob={a+" & "+b:counts(found[a]&found[b]) for a,b in INTERSECTIONS},
                variants=variants),exceptions


if __name__=="__main__":
    # Arguments are a bare census repository, then a local object database with blobs.
    paths, refs, meta = index(sys.argv[1])
    baseline = json.loads(Path(__file__).with_name("lineage.json").read_text())["snapshot"]
    assert meta["ref_manifest_sha256"]==baseline["ref_manifest_sha256"]
    record,missing = census(sys.argv[2],paths)
    print(json.dumps(record,indent=2,sort_keys=True))
    if missing:
        raise SystemExit("Source objects unavailable: "+str(len(missing)))
