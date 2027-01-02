"""Bounded top-level projection: label/latent value tokens are skipped, not decoded.
The complete original mixed JSON bytes are hashed first. After prediction sealing,
the original strict JSON decoder is used for the evaluation pass.
"""
import gzip
import io
import re
from consumer_io import need,loads
NUM=re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
WS=" \t\r\n"

def project(raw,wanted):
    need(type(raw) is bytes and 0<len(raw)<=65536 and type(wanted) is frozenset,"BOUNDED_PROJECTED_ROW")
    text=raw.decode("utf-8");n=len(text)
    def space(i):
        while i<n and text[i] in WS:i+=1
        return i
    def string(i):
        need(i<n and text[i]=='"',"JSON_STRING_START")
        j=i+1
        while j<n:
            c=text[j]
            if c=='"':return j+1
            need(ord(c)>=32,"JSON_STRING_CONTROL")
            if c=="\\":
                j+=1;need(j<n and text[j] in '"\\/bfnrtu',"JSON_ESCAPE")
                if text[j]=="u":
                    need(j+4<n and all(x in "0123456789abcdefABCDEF" for x in text[j+1:j+5]),"JSON_UNICODE_ESCAPE")
                    j+=4
            j+=1
        raise ValueError("UNTERMINATED_JSON_STRING")
    def span(i,depth=0):
        need(depth<=24 and i<n,"JSON_DEPTH_BOUND")
        c=text[i]
        if c=='"':return string(i)
        if c in "[{":
            close="]" if c=="[" else "}";j=space(i+1)
            if j<n and text[j]==close:return j+1
            while True:
                if c=="{":
                    j=space(string(j));need(j<n and text[j]==":","JSON_OBJECT_COLON");j=space(j+1)
                j=space(span(j,depth+1));need(j<n,"JSON_CONTAINER_END")
                if text[j]==close:return j+1
                need(text[j]==",","JSON_CONTAINER_COMMA");j=space(j+1)
        for literal in ("true","false","null"):
            if text.startswith(literal,i):return i+len(literal)
        m=NUM.match(text,i);need(m is not None,"JSON_PRIMITIVE_TOKEN")
        return m.end()
    i=space(0);need(i<n and text[i]=="{","TOP_OBJECT");i=space(i+1)
    out={};keys=set()
    if i<n and text[i]=="}":i=space(i+1)
    else:
        while True:
            start=i;end=string(i);key=loads(text[start:end])
            need(type(key) is str and key not in keys,"UNIQUE_TOP_KEYS");keys.add(key)
            i=space(end);need(i<n and text[i]==":","TOP_COLON");i=space(i+1)
            end=span(i)
            if key in wanted:out[key]=loads(text[i:end])
            i=space(end);need(i<n,"TOP_END")
            if text[i]=="}":i=space(i+1);break
            need(text[i]==",","TOP_COMMA");i=space(i+1)
    need(i==n and set(out)==set(wanted),"EXACT_SELECTED_KEYS_AND_COMPLETE_ROW")
    return out

def train_before_labels(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as z:expanded=z.read((4<<20)+1)
    need(len(expanded)<=4<<20,"TRAIN_EXPANSION_BOUND")
    lines=expanded.splitlines(keepends=True)
    need(len(lines)==384 and all(0<len(s)<=65536 and s.endswith(b"\n") for s in lines),"EXACT_TRAIN_LINES")
    rows=tuple(project(s,frozenset(("features","row_id","split"))) for s in lines)
    need(all(r["split"]=="train" and type(r["row_id"]) is int for r in rows)
         and len({r["row_id"] for r in rows})==384,"TRAIN_IDENTITIES")
    return rows,tuple(lines),len(expanded)
