"""Private offscreen widget hosting live native Calc rendering and input events."""
from pathlib import Path
import sys,os,time,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_cell import Server,require,I
from PyQt5.QtCore import Qt,QPoint
from PyQt5.QtWidgets import QApplication,QWidget,QLabel,QPushButton
from PyQt5.QtGui import QImage,QPainter
from PyQt5.QtTest import QTest
import numpy as np

class Tile(QWidget):
    def __init__(self,doc,parent,width,height):
        super().__init__(parent)
        self.setGeometry(0,42,width,height)
        self.setFocusPolicy(Qt.StrongFocus)
        self.doc=doc
        self.down=self.up=self.keycount=self.invocations=0
        self.drop=False;self.frame=QImage()
    def update_frame(self):
        w,h=self.width(),self.height()
        fmt=QImage.Format_ARGB32 if self.doc.mode==1 else QImage.Format_RGBA8888
        self.frame=QImage(self.doc.draw(w,h),w,h,fmt).copy()
        self.repaint()
    def paintEvent(self,event):
        if not self.frame.isNull():
            p=QPainter(self);p.drawImage(0,0,self.frame);p.end()
    def mousePressEvent(self,e):
        self.setFocus();self.down+=1
        if not self.drop:self.doc.f(16,None,I,I,I,I,I,I)(0,15*e.x(),15*e.y(),1,1,0)
    def mouseReleaseEvent(self,e):
        self.up+=1
        if not self.drop:self.doc.f(16,None,I,I,I,I,I,I)(1,15*e.x(),15*e.y(),1,1,0)
    def keyPressEvent(self,e):self.relay(e,0)
    def keyReleaseEvent(self,e):self.relay(e,1)
    def relay(self,e,action):
        self.keycount+=1
        commands={Qt.Key_0:(256,48),Qt.Key_1:(257,49),Qt.Key_Return:(1280,0)}
        if not self.drop and e.key()in commands:
            code,ch=commands[e.key()]
            self.doc.f(15,None,I,I,I)(action,ch,code)
    def undo(self):
        self.invocations+=1;self.doc.undo()

class Host(QWidget):
    def __init__(self,app,doc,n,m,q):
        super().__init__(None,Qt.FramelessWindowHint)
        self.app=app
        w=max(540,138*m+90);h=32*n+105
        self.setGeometry(0,0,w,h+42)
        self.label=QLabel(self)
        self.label.setTextFormat(Qt.PlainText);self.label.setText(q)
        self.label.setGeometry(6,0,w-116,42)
        self.cap=QPushButton('Undo',self)
        self.cap.setStyleSheet('QPushButton{background-color:#BE2461;color:white;border:0px;}')
        self.cap.setGeometry(w-105,5,100,30)
        self.tile=Tile(doc,self,w,h)
        self.cap.clicked.connect(self.tile.undo)
        self.blur=QWidget(self)
        self.blur.setStyleSheet('background-color:#343B42;')
        self.blur.setGeometry(0,42,105,h);self.blur.hide()
        self.shots=0
        self.show();self.activateWindow();self.app.processEvents()
    def photo(self):
        self.tile.update_frame();self.app.processEvents()
        # Only the owned virtual screen's window ID. Never grab a shared display.
        require(self.app.platformName()=='offscreen' and self.isVisible(),'private window required')
        img=self.screen().grabWindow(int(self.winId())).toImage().convertToFormat(QImage.Format_ARGB32)
        require(img.size()==self.size(),'screen extent')
        pixels=img.constBits();pixels.setsize(img.sizeInBytes())
        self.shots+=1
        return np.frombuffer(pixels,dtype=np.uint32).reshape(img.height(),img.width()).copy()
    def send(self,point,num=None):
        p=QPoint(*point)
        hit=self.childAt(p)
        require(hit is not None,'outside')
        QTest.mouseClick(hit,Qt.LeftButton,Qt.NoModifier,hit.mapFrom(self,p))
        if num is not None:
            require(self.focusWidget()is self.tile,'focus')
            QTest.keyClick(self.focusWidget(),Qt.Key_1 if num else Qt.Key_0)
            QTest.keyClick(self.focusWidget(),Qt.Key_Return)
        self.app.processEvents()

def bands(lines):
    z=np.flatnonzero(lines)
    return [(int(a[0]),int(a[-1]))for a in np.split(z,np.where(np.diff(z)>1)[0]+1)if len(a)>=10]
def scan(pixels,n,m):
    mask=(pixels==0xFF97EACA)|(pixels==0xFFFBD495)
    y=bands(np.sum(mask,axis=1)>8);x=bands(np.sum(mask,axis=0)>8)
    if len(x)!=m or len(y)!=n:return None
    coords={};marks=set()
    for i,(u,v) in enumerate(y):
        for j,(l,r)in enumerate(x):
            box=mask[u:v+1,l:r+1]
            if np.count_nonzero(box)<.60*box.size:return None
            p=pixels[u+1:v,l+1:r]
            dark=np.count_nonzero((p&0x00808080)==0)
            if 0<dark<6:return None
            if dark:marks.add((i,j))
            coords[(i,j)]=((l+r)//2,(u+v)//2)
    return coords,marks
def undo_location(pixels):
    ys,xs=np.nonzero(pixels==0xFFBE2461)
    require(len(xs)>100,'undo control missing')
    return (int(np.median(xs)),int(np.median(ys)))
def observe(win,n,m):
    p=win.photo();res=scan(p,n,m)
    require(res is not None,'uncertain grid')
    return res[0],res[1],p
def settle(win,n,m,want):
    for t in range(12):
        QTest.qWait(6 if not t else 14)
        a=observe(win,n,m)
        if a[1]==want:return a
    raise ValueError('unexpected visible edit')
def session(win,n,m,choices,path,simulate=False,demo=False):
    def capture(name):
        # The caller enables this path only for a hand-written synthetic case.
        if not demo:return
        require(win.app.platformName()=='offscreen','offscreen only')
        require(win.screen().grabWindow(int(win.winId())).save(str(path/(name+'.png'))),'demo')

    anchor,current,pixels=observe(win,n,m)
    require(not current,'expected empty grid')
    # Hide the first column inside this private window. Failure must block all events.
    win.blur.show();win.blur.raise_()
    refused=scan(win.photo(),n,m)is None
    win.blur.hide()
    require(refused and win.tile.down==0,'obscured grid accepted')
    anchor,current,pixels=observe(win,n,m)
    mask=(pixels==0xFF97EACA)|(pixels==0xFFFBD495)
    yr=bands(np.sum(mask,axis=1)>8)
    xr=bands(np.sum(mask,axis=0)>8)
    fixed_hits=fixed_total=changes=undone=dropped=0
    capture('empty')
    for k,goal in enumerate(choices):
        target=set(map(tuple,goal));old=current.copy();original=pixels.copy()
        while current!=target:
            cell=min(target^current)
            i,j=cell
            # A deliberately unobserved layout baseline uses a fixed offset and pitch.
            x,y=36+109*j+13,42+26+29+25*i+12
            fixed_total+=1
            fixed_hits+=int(xr[j][0]<=x<=xr[j][1] and yr[i][0]<=y<=yr[i][1])
            value=cell in target
            if simulate and not dropped:
                win.tile.drop=True;win.send(anchor[cell],value);win.tile.drop=False
                anchor,after,pixels=observe(win,n,m)
                require(after==current,'forced omission')
                dropped+=1
            win.send(anchor[cell],value)
            anchor,current,pixels=settle(win,n,m,current^{cell})
            changes+=1
        require(current==target,'commit mismatch')
        capture('choice'+str(k))
        win.tile.doc.save(path/('phase'+str(k)+'.xlsx'))
        if k==1:
            # Calc undoes its actual sequence of separate committed edits.
            # Distinct cells are updated in ascending order above.
            for cell in reversed(sorted(old^target)):
                win.send(undo_location(pixels))
                anchor,current,pixels=settle(win,n,m,current^{cell})
                undone+=1
            require(current==old,'did not restore')
            require(np.array_equal(pixels[42:],original[42:]),'pixel rollback')
            win.tile.doc.save(path/'restored.xlsx')
    t=win.tile
    require(t.up==t.down==changes+dropped and t.keycount==4*t.down and t.invocations==undone,'event tally')
    return dict(shots=win.shots,mutations=changes,undo_events=undone,missed_recovered=dropped,
        occlusion_refused=int(refused),pixel_rollback=True,mouse_pairs=t.down,key_pairs=t.keycount//2,
        nominal_inside=fixed_hits,nominal_trials=fixed_total,nominal_all=int(fixed_hits==fixed_total))
def main():
    os.umask(0o077)
    require('DISPLAY'not in os.environ and 'WAYLAND_DISPLAY'not in os.environ,'no shared display')
    app=QApplication(['own-sqa-ui','-platform','offscreen'])
    app.setQuitOnLastWindowClosed(False)
    require(app.platformName()=='offscreen','offscreen required')
    root=Path.cwd()
    srv=Server(root,Path(sys.argv[1]))
    rows=json.loads(sys.stdin.buffer.read())
    totals=[]
    for i,(n,m,prompt,answers)in enumerate(rows):
        path=root/str(i)
        doc=srv.load(path/'input.xlsx')
        try:
            win=Host(app,doc,n,m,prompt)
            try:totals.append(session(win,n,m,answers,path,True,len(sys.argv)==3 and sys.argv[2]=='demo'))
            finally:win.close();win.deleteLater();app.processEvents()
        finally:doc.close()
    srv.close()
    print(json.dumps(totals))
if __name__=='__main__':main()
