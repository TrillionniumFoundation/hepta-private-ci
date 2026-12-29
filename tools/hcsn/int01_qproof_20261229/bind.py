"""Re-encode all parsed blocks and compare the canonical bytes admitted by HIA."""
import argparse
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from lift import BLOCKS,parse,sources,need,sha


def split(label):
    name,args=label[:-1].split('(')
    return name,args.split(',') if args else []


def reconstruct(text,writer):
    body=parse(text,writer=writer)
    shape={'entry(old:u64,biased_delta:u64)':'ret(updated)'} if writer else BLOCKS
    blocks=[]
    for label,terminal in shape.items():
        name,keys=split(label)
        params=[dict(name=k.split(':')[0],type=k.split(':')[1]) for k in keys]
        ops=[dict(op=op,args=args,attrs={} if value is None else {'value':value},
                  out=[] if dest=='_' else [dict(name=dest,type=ty)]) for dest,ty,op,args,value in body[name]]
        if terminal.startswith('branch'):
            _,cond,left,right=terminal.split()
            term={'op':'branch','cond':cond}
            for key,choice in [('then',left),('else',right)]:
                target,args=split(choice)
                term[key]=dict(target=target,args=args)
        else:
            term=dict(op='ret',values=split(terminal)[1])
        blocks.append(dict(id=name,params=params,ops=ops,term=term))
    fn=dict(name='edit_mass' if writer else 'signed_mix',params=blocks[0]['params'],entry='entry',blocks=blocks,
            returns=['u64' if writer else 'u32'],effects=['trap'] if writer else ['read','write','trap'])
    doc=dict(schema='hepta.hia.program.v8' if writer else 'hepta.hia.program.v9',
             module='spectrum_update' if writer else 'joint_signed',functions=[fn])
    return json.dumps(doc,sort_keys=True,separators=(',',':')).encode()


def bind(repo,compiler):
    sys.path.insert(0,str(compiler))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import verify_program
    writer,readers=sources(repo)
    results={}
    for name,src in [('writer',writer),*[(str(k),v) for k,v in readers.items()]]:
        observed=verify_program(assemble_program(src.encode()))
        other=reconstruct(src,name=='writer')
        need(observed.canonical_bytes==other==verify_program(other).canonical_bytes,'program identity')
        results[name]=dict(source=sha(src.encode()),core=sha(other),bytes=len(other))
    return results


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('repo',type=Path)
    cli.add_argument('compiler',type=Path)
    a=cli.parse_args()
    print(json.dumps(bind(a.repo,a.compiler),indent=2,sort_keys=True))
