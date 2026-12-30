"""Private, in-process Qt application test surface. No input hooks or external windows."""
import os,sys,json,base64,math
if os.environ.get('QT_QPA_PLATFORM')!='offscreen':raise RuntimeError('offscreen only')
from PyQt5.QtCore import Qt,QPoint,QPointF,QRect,QBuffer,QIODevice,QEvent,QT_VERSION_STR
from PyQt5.QtGui import QImage,QPainter,QFont,QColor,QPen,QMouseEvent
from PyQt5.QtWidgets import QApplication,QWidget,QLabel,QPushButton
from PyQt5.QtTest import QTest

INK='#172936';SUB='#536b77';PAPER='#f5f4ee'
COLORS=['#0B827D','#DE6249','#6056AA','#CF8B28','#3E76BD','#A24B75']
SIDE=39
def good(v):
    return v.__class__==int and abs(v)<=205
def valid(points):
    return all(good(x)and good(z)for x,z in points)and all(max(abs(a-x),abs(c-z))>=SIDE for j,(x,z)in enumerate(points)for a,c in points[:j])
def project(p):return QPoint(246+p[0],246-p[1])

class Map(QWidget):
    def __init__(self,owner):
        super().__init__(owner);self.ui=owner;self.setGeometry(26,114,492,492)
        self.down=None;self.ghost=None;self.events=[0,0,0]
    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor('#fdfdf9'))
        p.setPen(QPen(QColor('#e7ece8')))
        for j in range(-5,6):
            a=246+39*j
            p.drawLine(a,31,a,461);p.drawLine(31,a,461,a)
        p.setPen(QPen(QColor('#9fbbb2'),1,Qt.DashLine))
        p.drawLine(246,26,246,466);p.drawLine(26,246,466,246)
        p.setPen(QColor(SUB));p.setFont(QFont('DejaVu Sans',8))
        for y,t in ((4,'NORTH'),(470,'SOUTH')):p.drawText(QRect(0,y,492,18),Qt.AlignCenter,t)
        if self.ui.pending:
            i,new=self.ui.pending;old=self.ui.points[i]
            p.setPen(QPen(QColor('#385e68'),2,Qt.DashLine));p.drawLine(project(old),project(new))
            r=project(new);p.drawRect(r.x()-20,r.y()-20,40,40)
        if self.ghost:
            p.setPen(QPen(QColor('#0b534f'),2,Qt.DashLine));p.drawRect(self.ghost.x()-20,self.ghost.y()-20,40,40)
        for j,q in enumerate(self.ui.points):
            v=project(q);x,z=v.x(),v.y()
            p.fillRect(x-19,z-15,39,39,QColor('#c3cec7'))
            p.fillRect(x-19,z-19,39,39,QColor('#1a363d'))
            p.fillRect(x-18,z-18,37,37,QColor(COLORS[j]))
            p.fillRect(x-16,z-17,33,2,QColor('#ffffff'))
        p.end()
    def mousePressEvent(self,e):
        self.events[0]+=1;self.down=None
        if self.ui.pending or e.button()!=Qt.LeftButton:return
        for j,q in enumerate(self.ui.points):
            v=project(q)
            if max(abs(e.x()-v.x()),abs(e.y()-v.y()))<=19:self.down=j;break
    def mouseMoveEvent(self,e):
        self.events[1]+=1
        if self.down is not None and e.buttons()&Qt.LeftButton:self.ghost=e.pos();self.repaint()
    def mouseReleaseEvent(self,e):
        self.events[2]+=1
        j=self.down;self.down=None;self.ghost=None
        if j is None or e.button()!=Qt.LeftButton:return self.ui.notice('No tile selected')
        q=(e.x()-246,246-e.y())
        b=list(self.ui.points);b[j]=q
        if not valid(b):return self.ui.notice('Position blocked')
        if math.dist(q,self.ui.points[j])<8:return self.ui.notice('No movement')
        self.ui.pending=(j,q);self.ui.ticket+=1;self.ui.notice('Move staged')

class Panel(QWidget):
    def __init__(self,points):
        super().__init__()
        assert 2<=len(points)<=6 and valid(points)
        self.setFixedSize(844,632);self.setObjectName('Panel')
        self.setStyleSheet("""#Panel {background:#f5f4ee;} QLabel {color:#172936;font-family:DejaVu Sans;}
        QPushButton { background:#e5ebe6; color:#23474a; border:1px solid #bacbc4; border-radius:7px; font: bold 14px 'DejaVu Sans';}
        QPushButton:disabled {color:#8b9a98;background:#eeefe9;border-color:#d6ded7;}
        QPushButton#commit:enabled {color:white;background:#115954;border-color:#115954;}
        QPushButton:pressed {background:#a7ddd7;}""")
        self.points=tuple(map(tuple,points));self.rev=0;self.ticket=0
        self.pending=None;self.history=[];self.future=[]
        self.triggers={};self.buttons={}
        def label(t,x,y,w,h,size,bold=False,sub=False):
            q=QLabel(t,self);q.setGeometry(x,y,w,h)
            q.setStyleSheet("font-size:%dpx;font-weight:%s;color:%s"%(size,'bold'if bold else'normal',SUB if sub else INK))
            return q
        label('TILE LAB',26,16,250,23,14,True,True)
        label('Arrange the tiles',26,41,470,48,31,True)
        label('LOCAL WORKSPACE',547,36,272,24,13,True,True)
        self.revlabel=label('',547,67,267,29,16)
        label('Instruction',547,113,267,28,14,True,True)
        self.text=label('Ready for a move',547,140,268,100,18,True);self.text.setWordWrap(True);self.text.setTextFormat(Qt.PlainText)
        self.result=label('',547,252,282,41,21,True)
        self.sub=label('',547,293,279,64,14,False,True);self.sub.setWordWrap(True)
        self.canvas=Map(self)
        for name,caption,x,y,w in [('commit','Apply move',547,382,268),('cancel','Discard',547,436,268),('undo','Undo',547,518,128),('redo','Redo',687,518,128)]:
            b=QPushButton(caption,self);b.setObjectName(name);b.setGeometry(x,y,w,42)
            b.clicked.connect(getattr(self,name));self.buttons[name]=b;self.triggers[name]=0
        label('Each grid cell is one tile.',547,577,276,23,13,False,True)
        self.notice('Ready')
    def notice(self,s):
        self.status=s;self.result.setText(s);self.revlabel.setText('Revision %03d'%self.rev)
        self.buttons['commit'].setEnabled(self.pending is not None)
        self.buttons['cancel'].setEnabled(self.pending is not None)
        self.buttons['undo'].setEnabled(self.pending is None and bool(self.history))
        self.buttons['redo'].setEnabled(self.pending is None and bool(self.future))
        self.sub.setText('Review the dashed target before applying.'if self.pending else 'Drag a tile to stage a move. Undo restores the previous layout.')
        self.canvas.update()
    def commit(self):
        self.triggers['commit']+=1
        if not self.pending:return
        i,q=self.pending;self.pending=None
        b=list(self.points);b[i]=q
        if not valid(b):return self.notice('Position blocked')
        self.history.append(self.points);self.future.clear();self.rev+=1
        self.points=tuple(b);self.notice('Move applied')
    def cancel(self):
        self.triggers['cancel']+=1;self.pending=None;self.notice('Discarded')
    def undo(self):
        self.triggers['undo']+=1
        if not self.history or self.pending:return
        self.future.append(self.points);self.points=self.history.pop();self.rev+=1;self.notice('Undo complete')
    def redo(self):
        self.triggers['redo']+=1
        if not self.future or self.pending:return
        self.history.append(self.points);self.points=self.future.pop();self.rev+=1;self.notice('Redo complete')

def capture(widget):
    img=QImage(widget.size(),QImage.Format_RGB32);img.fill(QColor('#ffffff'))
    widget.render(img)
    b=QBuffer();b.open(QIODevice.WriteOnly)
    if not img.save(b,'PNG'):raise RuntimeError('png')
    return base64.b64encode(b.data()).decode()

def exercise(app,ui,r):
    op=r['op'];tag='ok';w=ui.canvas
    if op=='view':pass
    elif type(r.get('rev'))is not int or r.get('rev')!=ui.rev:tag='stale'
    elif op=='drag':
        if ui.pending:tag='busy'
        else:
            src,dst=r['src'],r['dst']
            if any(type(x)is not int or not 0<=x<492 for x in [*src,*dst]):tag='bounds'
            else:
                ui.text.setText(r['text'][:130]);p,q=QPoint(*src),QPoint(*dst)
                QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,p)
                for k in (1,2,3):
                    at=QPointF(p+(q-p)*k/3)
                    # Own widget only. No system pointer moves.
                    app.sendEvent(w,QMouseEvent(QEvent.MouseMove,at,Qt.NoButton,Qt.LeftButton,Qt.NoModifier))
                QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,q)
                tag='staged'if ui.pending else'rejected'
    elif op in ui.buttons:
        if op in ('commit','cancel')and (type(r.get('ticket'))is not int or r.get('ticket')!=ui.ticket):tag='ticket'
        else:
            was=ui.triggers[op]
            QTest.mouseClick(ui.buttons[op],Qt.LeftButton)
            tag='clicked'if ui.triggers[op]==was+1 else'disabled'
    else:tag='bad-operation'
    app.processEvents()
    response=dict(tag=tag,rev=ui.rev,ticket=ui.ticket,enabled={k:b.isEnabled()for k,b in ui.buttons.items()},
                  mouse=w.events,clicked=ui.triggers,pixels=capture(w),status=ui.status)
    if r.get('panel'):response['frame']=capture(ui)
    return response

def main():
    app=QApplication(['tile-lab'])
    assert app.platformName()=='offscreen'
    app.setStyle('Fusion')
    ui=None
    for line in sys.stdin:
        request=json.loads(line)
        if request.get('op')=='close':break
        if request['op']=='init':
            if ui:ui.close()
            ui=Panel(request['points']);ui.show();app.processEvents()
            reply=exercise(app,ui,dict(op='view',panel=request.get('panel')))
            reply['qt']=QT_VERSION_STR
        else:reply=exercise(app,ui,request)
        print(json.dumps(reply,separators=(',',':')),flush=True)
    if ui:ui.close()
    app.processEvents()
if __name__=='__main__':main()
