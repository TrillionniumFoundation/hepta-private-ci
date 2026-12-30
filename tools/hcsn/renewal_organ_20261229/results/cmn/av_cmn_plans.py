"""Inspect phoneme plans on the local eSpeak engine, before making references.
The named synthetic digits and clothes are the public, fixed task vocabulary.
This check is intentionally separate from the HIA direct waveform source.
"""
import ctypes as c
import av_media_emit as ext
VALID='cmn-latn-pinyin'
LETTERS='零一二三四五六七八九'
EXPECTED=("l'i35N_|","j'i55_|","'@r51_|","s'a55n_|","s'i[51_|","w'u214_|","l'iou51_|","tS;h'i55_|","p'A55_|","tS;'iou214_|")
PINYIN='ling2 yi1 er4 san1 si4 wu3 liu4 qi1 ba1 jiu3'.split()

def plans(s,voice,tokens):
    L=s.lib
    if L.espeak_SetVoiceByName(voice.encode())!=0: raise RuntimeError('voice')
    L.espeak_TextToPhonemes.restype=c.c_char_p
    L.espeak_TextToPhonemes.argtypes=[c.POINTER(c.c_void_p),c.c_int,c.c_int]
    seq=[]
    for a in tokens:
        buf=c.create_string_buffer(a.encode())
        p=c.cast(buf,c.c_void_p)
        v=L.espeak_TextToPhonemes(c.byref(p),1,0)
        if v is None:raise RuntimeError('phoneme plan')
        seq.append(v.decode('utf8'))
    return seq

def audit(s):
    out={'version':s.version}
    for v in ('cmn',VALID):
        d=plans(s,v,LETTERS)
        c=plans(s,v,ext.CN)
        out[v]=dict(digits=d,clothes=c,unexpected_digits=[k for k,t in enumerate(d)if t!=EXPECTED[k]],
            digits_en=[k for k,t in enumerate(d)if '(en)' in t],
            clothes_en=[k for k,t in enumerate(c)if '(en)' in t],
            agrees_explicit_pinyin=plans(s,v,PINYIN)==d)
    return out

def verified(s):
    d=audit(s)
    if d[VALID]['unexpected_digits'] or not d[VALID]['agrees_explicit_pinyin']:
        raise RuntimeError('Do not substitute a different pronunciation provider')
    return d