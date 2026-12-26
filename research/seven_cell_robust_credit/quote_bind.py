"""Materialize a temporary lib test using the existing, frozen Agentd test issuer. Never change installed config."""
from hashlib import sha256
from pathlib import Path
import sys

ORIGINAL = "bbe7ac34a6212998625a8143fc288607baca67027abdb2fc6bdc221653bd9313"


def bind(source,case):
    if sha256(source).hexdigest()!=ORIGINAL or not source.endswith(b"}\n"):
        raise ValueError("automation host")
    body = source.decode()
    a = body.index("        let contract_signer = SigningKey::from_bytes(")
    b = body.index("        let grant = signed_final_use(",a)
    setup = body[a:b]
    if setup.count("server.uri()")!=4:
        raise ValueError("fixture endpoints")
    setup = setup.replace("server.uri()","provider")
    marker = "        // REGISTER_PROVIDER\n"
    if case.count(marker)!=1:
        raise ValueError("setup")
    child = case.replace(marker,setup)
    return (body[:-2]+'\n    include!("quote_effect_tests.rs");\n}\n').encode(),child.encode()


if __name__=="__main__":
    host,case,out = map(Path,sys.argv[1:])
    out.mkdir(mode=0o700)
    for name,buf in zip(("automation_effect_host.rs","quote_effect_tests.rs"),
                        bind(host.read_bytes(),case.read_text()),strict=True):
        with (out/name).open("xb") as f:
            f.write(buf)
        print(name,sha256(buf).hexdigest())
