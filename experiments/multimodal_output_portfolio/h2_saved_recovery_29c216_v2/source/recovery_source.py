"""Full new package coverage, including vendored active import directories."""
from pathlib import Path
import h2_saved_contract as C
import h2_saved_io as io
from h2_saved_inventory import walk_files


def inventory(root,source_sha,checkpoint=lambda:None):
    root=Path(root);result=io.source_inventory(root,source_sha)
    expected=set(result['files'])|{'SOURCE_MANIFEST.json'};actual=set();metrics={}
    for path,name,word in walk_files(root,checkpoint,file_cap=512,byte_cap=C.SOURCE_CAP,metrics=metrics):
        io.require(name not in actual,'one new-source member identity');actual.add(name)
    io.require(actual==expected,'no extra or missing files in the full active/vendor source closure')
    result['whole_package_names_checked']=len(actual)
    return result
