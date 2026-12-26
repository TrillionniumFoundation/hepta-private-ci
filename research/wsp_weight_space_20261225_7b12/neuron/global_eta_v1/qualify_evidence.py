"""Data-free exact codecs and declared maximum output envelopes."""
from fractions import Fraction as F
import os
from pathlib import Path
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parent/'alpha_value_v2'))
import io_tools as io
import evidence as ev
import evidence_decode as decode


def main():
    cpu=time.process_time()
    p=io.load(HERE/'SYNTHETIC_IO_PROTOCOL.json')
    for name,pin in p['sources'].items():assert io.pin(io.read(HERE/name))==pin
    checks=0;rejects=0
    destination=Path(tempfile.mkdtemp(prefix='wsp-global-eta-io-7b12-'))
    initial=Path.cwd();os.chdir(destination)
    try:
        # Two coprime full-width magnitudes exercise the declared byte ceiling.
        wide=F((1<<65535)-1,(1<<65535)+1)
        rows=[(wide,)]*833
        parts=ev.slots('CLOSURE',rows,4,209,1)
        total=[]
        for part in parts:
            raw=Path(part['file']).read_bytes();first,actual=decode.slots(raw)
            assert first==part['first_row'] and actual==rows[first:first+part['rows']]
            assert len(raw)<=3426157 and io.pin(raw)=={key:part[key] for key in ('bytes','sha256')}
            total.extend(actual);checks+=len(actual)
        assert total==rows
        eta_rows=[(F(i,275),-wide) for i in range(276)]
        for part in ev.slots('ETA',eta_rows,2,138,2):
            raw=Path(part['file']).read_bytes();first,actual=decode.slots(raw)
            assert actual==eta_rows[first:first+part['rows']] and len(raw)<=2267912
            checks+=len(actual)*2
        denominator=1<<65535
        pmf={(F(i-53,53),1):F(1,denominator) for i in range(53)}
        pmf[(F(1),7)]=F(denominator-53,denominator)
        artifact=ev.pmf('PMF',pmf);raw=Path(artifact['file']).read_bytes()
        assert decode.pmf(raw)==pmf and len(raw)<=453060;checks+=54
        for damaged in (raw+b'X',raw[:15],raw[:16]+b'\x00'+raw[17:]):
            try:decode.pmf(damaged)
            except (AssertionError,ValueError):rejects+=1
            else:raise AssertionError('malformed PMF accepted')
        try:ev.atomic('SUMMARY.json',{'large':'x'*(1024**2)})
        except AssertionError:rejects+=1
        else:raise AssertionError('JSON envelope accepted')
        for part in ev.slots('CLOSURE',[],4,209,1):
            _,actual=decode.slots(Path(part['file']).read_bytes());assert actual==[];checks+=1
        maximum=4*(20+209*16393)+2*(20+138*(41+16393))+8*(54*(8192+46)+8192+16)+4*1024**2
        assert maximum==26059236 and maximum+2*65536+2*8*1024**2==42967524<64*1024**2
        result=dict(schema='hepta-global-eta-IO-qualification-v1',completed=True,
            exact_roundtrip_values=checks,malformed_rejections=rejects,
            maximum_science_bytes=maximum,maximum_with_attestations_and_logs=42967524,
            maximum_scientific_file_bytes=3426157,CPU_seconds=time.process_time()-cpu,
            real_Actor_calls=0,real_DPs=0,new_worlds=0,temporary_fixture_directory=str(destination),
            source_protocol=io.pin(io.read(HERE/'SYNTHETIC_IO_PROTOCOL.json')))
    finally:os.chdir(initial)
    io.save(HERE,'SYNTHETIC_IO_QUALIFICATION.json',result)
    print(io.encoded(result).decode())


if __name__=='__main__':main()
