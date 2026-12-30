"""Read Android fixture output bytes, decode each independently, compare to the inferred classes."""
from pathlib import Path
from hashlib import sha256
import json
import wave
import numpy as np

DATA = Path(".")
SEGMENTS = ["1111110","0110000","1101101","1111001","0110011","1011011",
            "1011111","1110000","1111111","1111011"]


def read_digit(pixels):
    if len(pixels)!=540:
        raise ValueError("expected one 18x30 frame")
    probes = ((9,2),(15,8),(15,22),(9,27),(2,22),(2,8),(9,15))
    return SEGMENTS.index("".join("1" if pixels[y*18+x]>127 else "0" for x,y in probes))


def check():
    text = (DATA/"digits.txt").read_text(encoding="ascii")
    if len(text)!=20 or not text.isdigit():
        raise ValueError("digit stream mismatch")
    expected = list(map(int,text))
    pgm = (DATA/"digit.pgm").read_bytes().split(b"\n",3)
    if pgm[:3]!=[b"P5",b"18 30",b"255"] or read_digit(pgm[-1])!=expected[0]:
        raise ValueError("PGM mismatch")
    with wave.open("codes.wav","rb") as fp:
        if (fp.getnframes(),fp.getframerate(),fp.getsampwidth(),fp.getnchannels())!=(16000,8000,2,1):
            raise ValueError("unexpected audio format")
        s = np.frombuffer(fp.readframes(16000),dtype="<i2").reshape(20,800)
        peak = abs(np.fft.rfft(s,axis=1)).argmax(1)*10
    if not np.array_equal(peak,400+100*np.array(expected)):
        raise ValueError("audio tone mismatch")
    with open("digits.y4m","rb") as f:
        if f.readline()!=b"YUV4MPEG2 W18 H30 F50:1 Ip A1:1 Cmono\n":
            raise ValueError("bad y4m format")
        for i in range(100):
            if f.readline()!=b"FRAME\n" or read_digit(f.read(540))!=expected[i//5]:
                raise ValueError("frame mismatch")
        if f.read():
            raise ValueError("unexpected extra frame")
    return dict(digits=text,decoded_segments=1,audio_codes=20,frames=100,
                bytes_sha256={p:sha256(Path(p).read_bytes()).hexdigest()
                         for p in ("digits.txt","digit.pgm","codes.wav","digits.y4m")})


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True))
