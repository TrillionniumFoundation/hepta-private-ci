"""Visible controlled-language syntax. There are no names or factual edges here."""
import unicodedata

# Anchor each question with one fixed left and right side. IDs are relation indices.
PATTERNS={
 (0,):{
   'en':('Which room hosts {}?', 'Where is {} based?'),
   'zh':('哪个房间接待{}？','{}在哪个房间？')},
 (0,1):{
   'en':('Which terminal is in the room hosting {}?', 'Which terminal serves {}?'),
   'zh':('接待{}的房间使用哪台终端？','{}由哪台终端服务？')},
 (0,1,2):{
   'en':('Which card does the terminal serving {} produce?',
         'What card is issued for {}?'),
   'zh':('服务{}的终端输出哪种卡？','{}会拿到哪种卡？')},
 (1,):{
   'en':('Which terminal is installed in {}?', 'What terminal does {} use?'),
   'zh':('{}装有哪台终端？','哪台终端安装在{}？')},
 (1,2):{
   'en':('Which card is produced by the terminal in {}?', 'What card is issued in {}?'),
   'zh':('{}的终端输出哪种卡？','在{}发放哪种卡？')},
 (2,):{
   'en':('Which card does {} produce?', 'What does {} print?'),
   'zh':('{}输出哪种卡？','{}打印哪种卡？')}
}


def normalize(s):
    if type(s) is not str or not 0<len(s)<=384 or any(
       unicodedata.category(c).startswith('C') for c in s):
        raise ValueError('text')
    return ' '.join(unicodedata.normalize('NFC',s).casefold().split())


def parse(text):
    """Unique longest literal context. No graph or data driven paraphrase inference."""
    try:
        line=normalize(text)
    except ValueError:
        return None
    hits=[]
    for path,languages in PATTERNS.items():
        for lang,patterns in languages.items():
            for form in patterns:
                prefix,suffix=form.casefold().split('{}')
                if line.startswith(prefix) and line.endswith(suffix):
                    a=len(prefix)
                    b=len(line)-len(suffix)
                    if a>=b:
                        continue
                    value=line[a:b].strip()
                    if value and len(value.encode('utf-8'))<=64:
                        hits.append((len(prefix)+len(suffix),lang,path,value))
    if not hits:
        return None
    matches={h[1:] for h in hits if h[0]==max(x[0] for x in hits)}
    return next(iter(matches)) if len(matches)==1 else None
