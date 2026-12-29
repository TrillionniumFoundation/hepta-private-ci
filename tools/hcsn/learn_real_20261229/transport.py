"""Inserted in the offline test runner. Reads only the explicitly supplied archive."""
import lzma

PREFIX='cell_journal::tests::temporal::v2::real::'
CASES=['actions_seven_head_prefix_and_successor']


def install_input(common,work):
    supplied=Path(sys.argv[1])
    ensure(supplied.is_absolute() and supplied.is_dir(),'absolute temporary directory required')
    pack=bytearray()
    index=0
    while len(pack)<WIRE['length']:
        path=supplied/('block_'+str(index))
        ensure(path.is_file() and not path.is_symlink(),'data block')
        size=path.stat().st_size
        ensure(size==min(250000,WIRE['length']-len(pack)),'block length')
        block=path.read_bytes()
        ensure(len(block)==size,'readback length')
        pack.extend(block)
        index+=1
    ensure(len(pack)==WIRE['length'] and sha(pack)==WIRE['xz_sha256'],'transport')
    data=lzma.decompress(pack,format=lzma.FORMAT_XZ,memlimit=64<<20)
    ensure(len(data)==WIRE['bytes'] and sha(data)==WIRE['sha256'],'packet')
    (work/'packet.bin').write_bytes(data)
    common.update(Q61_PACKET=str(work/'packet.bin'),Q61_FEATURES=str(work/'features.bin'),
                  Q61_REPORT=str(work/'scores.bin'))


def collect(work,records):
    features=(work/'features.bin').read_bytes()
    output=(work/'scores.bin').read_bytes()
    ensure(len(features)==92*16*32*8 and sha(features)==WIRE['feature_sha256'],'encoded event')
    ensure(len(output)==92*6*10*8 and sha(output)==WIRE['scores_sha256'],'credit or posterior')
    actual=records[PREFIX+CASES[0]]
    expected=['REAL-COUNTS 92 1472 41216 552 94300 644 460',
              'REAL-SQUARED '+' '.join(str(v) for v in WIRE['squared'])]
    ensure(actual==expected,repr(actual))
    return dict(packet=WIRE['sha256'],xz=WIRE['xz_sha256'],features=sha(features),scores=sha(output),
                numerator=WIRE['squared'],denominator=644*(1<<48),online=False,full_trunk_in_rust=False)

