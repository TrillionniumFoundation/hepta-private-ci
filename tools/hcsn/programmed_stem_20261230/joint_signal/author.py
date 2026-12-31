"""Offline direct coefficient compiler. No cue audio or external letters."""
from pathlib import Path
from hashlib import sha256
import struct
import json

HERE=Path(__file__).resolve().parent
DIGITS='zero one two three four five six seven eight nine'.split()
# Letter grids use five bits per row, high bit left. Original lettering.
FORMS={
 '0':[14,17,19,21,25,17,14],'1':[4,12,4,4,4,4,14],'2':[14,17,1,2,4,8,31],
 '3':[30,1,1,14,1,1,30],'4':[2,6,10,18,31,2,2],'5':[31,16,16,30,1,1,30],
 '6':[6,8,16,30,17,17,14],'7':[31,1,2,4,8,8,8],'8':[14,17,17,14,17,17,14],
 '9':[14,17,17,15,1,2,12],
 'W':[17,17,17,21,21,21,10],'A':[14,17,17,31,17,17,17],'I':[14,4,4,4,4,4,14],
 'T':[31,4,4,4,4,4,4],'H':[17,17,17,31,17,17,17],'E':[31,16,16,30,16,16,31],
 'L':[16,16,16,16,16,16,31],'D':[30,17,17,17,17,17,30],
 'V':[17,17,17,17,17,10,4],'O':[14,17,17,17,17,17,14],'N':[17,25,25,21,19,19,17]}
# Four status words share the phone inventory of the ten spoken digits.
STATES=[
 ('wait',[('W',80),('EY',152),('IH',80),('sil',60),('T',28),('HH',32)]),
 ('held',[('HH',88),('EH',176),('L',104),('sil',36),('D',44)]),
 ('void',[('V',112),('AO',136),('IH',108),('sil',40),('D',44)]),
 ('denied',[('D',40),('IH',84),('N',88),('AA',116),('IH',112),('sil',40),('D',44)])]
COLORS=['101925','1C2B3C','F4F8FC','607A93','F1BD65','6BDFCE','A2B8FF','FF9378']


def build(*,original=False):
    data=(HERE.parent/'voice_output/WEIGHTS.json').read_bytes()
    if sha256(data).hexdigest()!='7050469a43f02c0bd22ddf3035505bd586731fe685eb96cf180c9911d7fe9a2c':
        raise ValueError('changed authored source')
    cfg=json.loads(data)
    phones=cfg['phones']|{
        'L':[365,1120,2440,3350,.52,.006,1680,780],
        'D':[345,1650,2610,3460,.16,.19,3000,900]}
    words=STATES
    clock=[25,5,7,6,4,6,320,168]
    if not original:
        clock=[25,5,6,3,2,6,320,168]
        cfg.update(sample_rate=16000,transition_ms=28,pitch_hz=[118,23,-26],harmonics=70,
                   harmonic_fade_hz=[6110,7600],source_tilt=.61,source_floor=.02,
                   peak_gain=[1.,1.15,.83,.59])
        for symbol in ('Z','S','TH','F','V','T','K','HH'):
            row=phones[symbol]
            row[6]=round(min(6300,row[6]*1.65))
            row[7]=round(row[7]*1.36)
        phones['D']=[305,1760,2590,3370,.18,.075,3820,1080]
        phones['L']=[350,1140,2640,3390,.68,.005,1500,700]
        cfg['segments_ms'][9]=[('N',88),('AA',120),('IH',88),('N',64)]
        words=[STATES[0],('held',[('HH',104),('EH',140),('L',96),('sil',24),('D',36)]),
               STATES[2],('denied',[('D',52),('IH',92),('N',100),('AA',112),('IH',96),('D',24)])]
    settings=[cfg['sample_rate'],cfg['tick_ms'],cfg['edge_ms'],cfg['transition_ms'],cfg['seed'],
              *cfg['pitch_hz'],*[round(a*10) for a in cfg['pitch_wobble_hz']],cfg['harmonics'],
              *cfg['harmonic_fade_hz'],round(100*cfg['source_tilt']),*cfg['bandwidth_hz'],
              *[round(100*a) for a in cfg['peak_gain']],round(100*cfg['source_floor']),
              round(100*cfg['drive']),round(10*cfg['dt']),*[round(a*100) for a in cfg['envelope_mix']],
              cfg['pcm_peak']]
    # 25 fps, outer pads, gap after state, digit gap, 5x7 letter scale, width, height.
    settings.extend(clock)
    buf=bytearray(b'JR01')
    buf+=struct.pack('<38h',*settings)
    names=list(phones)
    buf.append(len(names))
    for row in phones.values():
        buf+=struct.pack('<8H',*(round(x*1000) if j in (4,5) else x for j,x in enumerate(row)))
    for name,order in list(zip(DIGITS,cfg['segments_ms']))+words:
        buf+=bytes([len(name)])+name.encode('ascii')+bytes([len(order)])
        for sound,ms in order:
            if ms%4:raise ValueError('clock alignment')
            buf+=bytes([names.index(sound),ms//4])
    # Incoming state slots address a word and an accent. Digits use the same lexical table.
    for idx in range(4):
        buf+=bytes([10+idx,4+idx])
    buf+=bytes.fromhex(''.join(COLORS))
    buf.append(len(FORMS))
    for key,grid in FORMS.items():
        buf+=bytes([ord(key),*grid])
    if len(buf)*8>10216:
        raise ValueError('budget')
    return bytes(buf)


def report():
    b=build()
    return dict(nbits=len(b)*8,hex=b.hex(),sha256=sha256(b).hexdigest())


if __name__=='__main__':
    print(json.dumps(report(),sort_keys=True,indent=1))
