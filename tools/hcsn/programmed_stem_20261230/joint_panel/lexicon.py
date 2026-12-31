"""The only verbal vocabulary shared by the renderer and the reader."""
LANGS=('en','es','zh')
PLACES=('Mira Lake','Silver Mark','Amber Crown')
STATES=('pending','hypothesis','stored','revoked')
REQUIRED=('phase','place','ticket','time','action')
CAPTIONS={
    'phase':('Status','Estado','状态'),
    'place':('Venue','Lugar','地点'),
    'ticket':('Ticket','Número','票号'),
    'time':('Clock','Hora','时间'),
    'action':('Action','Acción','执行'),
    'past':('Previous','Anterior','上次'),
    'queue':('Queue','Cola','队列'),
    'other':('Archive','Archivo','归档')}
WORDS={
    'pending':('Pending','Pendiente','待核'),
    'hypothesis':('Candidate','Propuesta','候选'),
    'stored':('Stored','Guardado','已存'),
    'revoked':('Revoked','Retirado','已撤销'),
    'unobserved':('Unobserved','Sin observar','未观测'),
    'done':('Executed','Ejecutado','已执行'),
    'hidden':('Hidden','Oculto','隐藏')}


def phrases():
    return [(i,word) for i,row in {**CAPTIONS,**WORDS}.items() for word in row]+[(p,p) for p in PLACES]
