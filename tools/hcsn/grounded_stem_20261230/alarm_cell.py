"""A physically separate alarm recognizer, with positive object and refusal channels."""
from pathlib import Path
import json,sys
import numpy as np
from . import massive_cell as m, massive_eval as e, bind_cell as b, bind_eval as be
from .scale_replay import require

HERE=m.HERE
LANG=("en","es","fr")
INDEX=b.INDEX[0]
# Object, create, delete, query, modify, silence, snooze, other service, negation, scheduling.
LEX={
"en":("alarm*|wake me|wake up|wake us|wake call",
      "set|create|start|add|make|schedule|put|wake me|wake us|need|new|want|go off at",
      "delete|remove|cancel|clear|erase|get rid of|unset|discard",
      "what|when|which|how many|how long|show|list|check|tell|do i have|is there|are there|display|any alarms|what s|whats",
      "change*|move*|shift|reschedule*|edit*|modify|update*|adjust*|reset*|rename*|later than|earlier|instead|replace*",
      "silence|dismiss*|mute*|quiet|stop|turn off|switch off|disable|turn on|enable|deactivate|activate|shut off",
      "snooz*|postpone*|delay*|again|more minute*|push back",
      "timer*|remind*|calendar*|music|song*|security|smoke|fire|car alarm|door|system|sound*|ringtone*|notification*|volume",
      "don t|dont|do not|not|never|no longer|except|without| or ",
      "for|at|tomorrow|every|daily|morning|tonight|am|pm|o clock"),
"es":("alarma*|despertador*|despierta*|despertarme|levanta*",
      "pon|poner|ponme|program*|configura*|crea*|anad*|agreg*|despierta*|despertarme|nueva|establece*|quiero|necesito|fija*",
      "borr*|elimin*|cancel*|quit*|suprim*|limpi*",
      "que|cuando|cual*|cuant*|muestra*|dime|tengo|hay|ver|revisa*|lista|ensenam*",
      "cambi*|muev*|modific*|reprogram*|ajust*|actualiz*|renombr*|edita*|en lugar",
      "silencia*|deten*|parar|para la alarma|apag*|desactiva*|activa*|encien*",
      "pospon*|aplaza*|retras*|otra vez|minutos mas",
      "temporizador*|record*|avisa*|calendario*|musica|cancion*|seguridad|incendio*|humo|coche*|puerta|sistema|sonido*|tono*|volumen",
      "no|sin|nunca|excepto|o",
      "para|a las|a la|manana|diari*|cada|noche|am|pm"),
"fr":("alarme*|reveil*|reveille moi",
      "mets|mettre|cre*|ajout*|programme*|regle*|fixe*|reveille*|veux|besoin|nouveau|nouvelle|defini*",
      "supprim*|retir*|annul*|effac*|enlev*",
      "quand|quel*|combien|montre*|affich*|liste*|dis moi|ai je|est ce|verifi*|y a t il",
      "chang*|deplac*|reprogramm*|modifi*|edite*|renomm*|remplace*|ajust*|avance*",
      "arrete*|etein*|desactiv*|active*|coupe*|silenc*|stop*",
      "reporte*|snooz*|repouss*|encore|minutes de plus",
      "minuteur*|rappel*|rappelle*|calendrier*|musique|chanson*|securite|incendie*|fumee|voiture|porte|systeme|sonnerie*|volume",
      "ne|pas|sans|sauf|jamais|ni",
      "pour|a|demain|tous|chaque|matin|soir|heures|midi|minuit")}


def flags(lang,text):
    s=m.normalize(lang,text)
    def match(x):
        return any(" "+(k[:-1] if k.endswith("*") else k+" ") in s
                   for k in (word.strip() for word in x.split("|")))
    f=list(map(match,LEX[lang]))
    # A query about an already set alarm should not be reinterpreted as a new request.
    if f[3]:
        f[1]=False
    if sum(f[1:4])>1:
        f[8]=True
    f[9]=f[9] and not any(f[1:4])
    return [LANG.index(lang)*10+j for j,u in enumerate(f) if u]


def rules(idx):
    v={i%10 for i in idx}
    if 0 not in v or v.intersection({4,5,6,7,8}):
        return -1
    for j in (1,2,3,9):
        if j in v:
            return int(INDEX[(j-1) if j<=3 else 0])
    return -1


def extra():
    w=np.zeros((30,62),dtype=np.int64)
    for i,x in enumerate(w):
        j=i%10
        if j==0:
            x[0]=9
        elif 4<=j<=8:
            x[1]=12
        else:
            x[INDEX+2]=-6 if j!=9 else -4
            x[2+INDEX[(j-1) if j<=3 else 0]]=12 if j!=9 else 9
    return w


def table(w,a,service):
    blank=np.pad(b.tensor(w,a),((0,30),(2,0)))
    if service:
        blank[982:]=extra()
    return blank


def export(weights,blocks,vm):
    lock=be.lock(vm)
    w=e.physical(blocks)
    a=json.loads((HERE/"bind_plan.json").read_bytes())["settings"]["main"]["alpha"]
    x,y=table(w,a,False),table(w,a,True)
    require(np.count_nonzero(y!=x)==54,"field extent")
    model=m.Bank(weights,"0.1B",np.zeros_like(x))
    model.writable[:]=x
    old=model.digest()
    before,e0=model.sweep()
    require(np.array_equal(before,x) and model.actions()==model.ref,"prior")
    try:
        model.writable[982:]=y[982:]
        new=model.digest()
        q,e1=model.sweep()
        require(np.array_equal(q,y) and model.actions()==model.ref and new!=old,"installation")
        model.writable[982:]=0
        back,e2=model.decode(slice(982,None))
        undo=model.digest()
        require(undo==old and not back.any(),"rollback")
        model.writable[982:]=y[982:]
        again,e3=model.sweep()
        replay=model.digest()
        require(replay==new and np.array_equal(again,q) and model.actions()==model.ref,"replay")
    finally:
        model.writable[:]=x
    require(model.digest()==old,"terminal")
    return dict(lock=lock,shape=list(y.shape),old=old,new=new,back=undo,replay=replay,
                parent=m.c.fingerprint(before),active=m.c.fingerprint(q),act=model.ref,
                coefficients=int(np.count_nonzero(q!=before)),max_error=max(e0,e1,e2,e3))


if __name__=="__main__":
    print(json.dumps(export(*(Path(x) for x in sys.argv[1:])),sort_keys=True))
