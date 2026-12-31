"""Private synthetic application. QAbstractButton receives real in-process events.
No desktop integration, account, network, external storage or global pointer.
"""
from pathlib import Path
import os,sqlite3,random,io,sys,subprocess,json,struct
os.environ['QT_QPA_PLATFORM']='offscreen'
os.environ['QT_SCALE_FACTOR']='1'
os.environ['QT_AUTO_SCREEN_SCALE_FACTOR']='0'
from PyQt5.QtWidgets import QApplication,QWidget,QAbstractButton
from PyQt5.QtGui import QPainter,QColor,QFont,QFontDatabase
from PyQt5.QtCore import Qt,QBuffer,QByteArray,QIODevice,QPoint,QRect
from PyQt5.QtTest import QTest
ROOT=Path(__file__).resolve().parent
ACTIONS=('COUNT','SIZE','TOPPING','STYLE','AMOUNT','DRINK','PACK','VOLUME','OMIT')
KEYS=ACTIONS+('SAVE','CLEAR','UNDO')
def require(ok):
    if not ok:raise ValueError('invalid synthetic request')
def app():
    a=QApplication(['private','-platform','offscreen'])
    require(a.platformName()=='offscreen')
    f=QFontDatabase.addApplicationFont(os.environ.get('DRAFT_FONT','/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'))
    require(f>=0)
    a.setQuitOnLastWindowClosed(False)
    return a
def plate(painter,x,y,w,h,t,fill):
    p=painter
    p.fillRect(x,y,w,h,QColor(fill))
    p.setPen(QColor('#101721'))
    q=QFont('DejaVu Sans Mono');q.setPixelSize(24)
    q.setHintingPreference(QFont.PreferFullHinting)
    p.setFont(q)
    for i,c in enumerate(t):p.drawText(x+9+i*16,y+(h-18)//2+18,c)
class Button(QAbstractButton):
    def __init__(self,text,parent):
        super().__init__(parent)
        self.setText(text)
    def paintEvent(self,e):
        p=QPainter(self)
        theme=self.parentWidget().colors
        color=theme[int(self.text()in ('UNDO','CLEAR','SAVE'))]
        plate(p,0,0,self.width(),self.height(),self.text(),color)
        p.end()
class Panel(QWidget):
    def __init__(self,folder,turn,epoch,word,seed):
        super().__init__()
        require(type(word)is str and word!='NONE'and word.isascii()and word.isalpha()and word.isupper()and 1<=len(word)<=8)
        self.conn=sqlite3.connect(str(Path(folder)/'draft.sqlite'))
        self.conn.execute('CREATE TABLE IF NOT EXISTS slot(id INTEGER PRIMARY KEY CHECK(id=1), turn INTEGER, epoch TEXT, label TEXT, literal TEXT)')
        self.conn.commit()
        self.epoch=epoch;self.turn=turn;self.literal=word
        self.phase='EMPTY';self.value='NONE';self.label='NONE';self.clicks=0
        row=self.conn.execute('SELECT turn,epoch,label,literal FROM slot').fetchone()
        if row and row[:2]==(turn,epoch) and row[2]in ACTIONS and row[3]==word:
            self.phase='DRAFT';self.label,self.value=row[2:]
        self.pending_wrong=bool(row and self.phase!='DRAFT')
        r=random.Random(seed)
        w,h=r.randint(140,154),r.randint(36,44)
        self.colors=r.choice([('#cbf3ff','#ffe9b9'),('#ddf8dc','#e1e4ff')])
        self.shift=r.randint(13,33)
        self.gap=r.randint(6,13)
        self.y=r.randint(52,65)
        self.w=w;self.h=h
        self.setFixedSize(2*self.shift+4*w+3*self.gap,self.y+4*h+4*self.gap+48)
        names=list(KEYS)
        r.shuffle(names)
        for i,k in enumerate(names):
            b=Button(k,self)
            b.setGeometry(self.shift+(i%4)*(w+self.gap),self.y+(1+i//4)*(h+self.gap)+13,w,h)
            b.clicked.connect(lambda checked,op=k:self.apply(op))
        self.show()
        QApplication.processEvents()
    def apply(self,k):
        self.clicks+=1
        if self.pending_wrong:return
        if k in ACTIONS and self.phase!='DRAFT':
            self.phase='STAGED';self.label=k;self.value=self.literal
        elif k=='SAVE'and self.phase=='STAGED':
            with self.conn:
                c=self.conn.execute('INSERT OR IGNORE INTO slot VALUES(1,?,?,?,?)',(self.turn,self.epoch,self.label,self.value))
            if c.rowcount==1:self.phase='DRAFT'
        elif k=='CLEAR'and self.phase=='STAGED':
            self.phase='EMPTY';self.label=self.value='NONE'
        elif k=='UNDO'and self.phase=='DRAFT':
            with self.conn:
                c=self.conn.execute('DELETE FROM slot WHERE id=1 AND turn=? AND epoch=? AND label=? AND literal=?',
                    (self.turn,self.epoch,self.label,self.value))
            if c.rowcount==1:
                self.phase='EMPTY';self.label=self.value='NONE'
        self.update()
    def paintEvent(self,e):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor('#102538'))
        p.setPen(QColor('#bbd3db'))
        f=QFont('DejaVu Sans Mono');f.setPixelSize(17);p.setFont(f)
        p.drawText(self.shift,29,'PRIVATE DRAFT   /   ROLE  +  LITERAL   /   LOCAL ONLY')
        for i,z in enumerate([self.phase,self.label,self.value]):
            plate(p,self.shift+i*(self.w+12+self.gap),self.y,self.w+12,self.h,z,'#ffffff')
        p.drawText(self.shift,self.height()-14,'Literal only. Meaning and amount require review.')
        p.end()
    def png(self):
        QApplication.processEvents()
        image=self.grab().toImage()
        x=QByteArray()
        buf=QBuffer(x);buf.open(QIODevice.WriteOnly)
        require(image.save(buf,'PNG',18))
        return bytes(x)
    def tap(self,point):
        QTest.mouseClick(self.windowHandle(),Qt.LeftButton,Qt.NoModifier,QPoint(*point),1)
        QApplication.processEvents()
    def finish(self):
        self.close()
        self.conn.close()
        self.deleteLater()
        QApplication.processEvents()
class Reader:
    def __init__(self,work):
        self.child=subprocess.Popen([sys.executable,'-I','-B',str(ROOT/'pizza_panel_reader.py')],
             stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=work,
             env={k:v for k,v in os.environ.items()if k in ('OPENBLAS_NUM_THREADS','DRAFT_FONT','HOME','LANG','LC_ALL')})
        self.count=0
    def see(self,b):
        self.count+=1
        self.child.stdin.write(struct.pack('>I',len(b))+b)
        self.child.stdin.flush()
        return json.loads(self.child.stdout.readline())
    def close(self):
        self.child.stdin.close()
        if self.child.wait(timeout=10)!=0:raise RuntimeError('reader')
