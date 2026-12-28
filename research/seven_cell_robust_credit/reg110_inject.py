"""Diagnostic test build only. Do not relax any decision or deadline."""
from pathlib import Path
from hashlib import sha256
import sys


def patch(src):
    assert sha256(src).hexdigest()=="273eea771deeab05883d034091455b4eec479808c881f8e0e34c22e9f9626b3a"
    code=src.decode()
    def insert(before,point):
        nonlocal code
        assert code.count(before)==1
        prefix=before[:len(before)-len(before.lstrip())]
        code=code.replace(before,prefix+'sample::account("'+point+'");\n'+before)
    insert("        let mut run = published_committed::open(","open")
    insert("                let (mut policy, writer, retained) = policy::sign_for_terminal(","signing")
    insert("                assert!(sink.lock().unwrap().replace((writer, retained)).is_none());","signed")
    insert("    let published = owner.get(&id(&run)).unwrap().expect(\"published run\");","returned")
    before="        assert_eq!(observed.len(), 1);"
    assert code.count(before)==1
    return code.replace(before,'''        assert_eq!(
            observed.len(),
            1,
            "objective_start prior error: {:?}",
            result.as_ref().err().map(ToString::to_string)
        );''').encode()


if __name__=="__main__":
    path=Path(sys.argv[1])
    path.write_bytes(patch(path.read_bytes()))
