"""Published source arm. This module has no dependency on any speech recognizer."""
import io,wave
from art_voice import render as _render
WIN=327
def render(y,style=0,*,pitch=1.,tract=1.,speed=1.,durations=None,equal=False,revert=False,native=None):
    if type(equal)is not bool or type(revert)is not bool:raise ValueError('boolean switches')
    return _render(y,style,mask=(0 if revert else WIN)+(16 if equal else 0),
            pitch=pitch,tract=tract,speed=speed,durations=durations,native=native)
def synth(y,style=0,**options):
    return render(y,style,**options)[0]
def wav(y,style=0,**options):
    data=synth(y,style,**options)
    stream=io.BytesIO()
    with wave.open(stream,'wb')as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000)
        f.writeframes(data.tobytes())
    return stream.getvalue()
