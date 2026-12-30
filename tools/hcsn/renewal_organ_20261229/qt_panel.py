"""Test-only offline desktop and synthesized touch panel. Receives no labels."""
import ctypes
import json
import sys
from PyQt5 import QtGui, QtCore, QtTest, QtWidgets as W, sip

app = W.QApplication([])
if app.platformName() != 'offscreen':
    raise RuntimeError("test renderer must be offscreen")
# Public QTest::createTouchDevice is not included in the Debian Python bindings.
factory = getattr(ctypes.CDLL('libQt5Gui.so.5'),
                  '_ZN5QTest17createTouchDeviceEN12QTouchDevice10DeviceTypeE')
factory.restype = ctypes.c_void_p
factory.argtypes = [ctypes.c_int]
device = sip.wrapinstance(factory(QtGui.QTouchDevice.TouchScreen), QtGui.QTouchDevice)


def act(btn, touch):
    if touch:
        seq = QtTest.QTest.touchEvent(btn,device)
        seq.press(0,btn.rect().center(),btn).commit()
        app.processEvents()
        seq.release(0,btn.rect().center(),btn).commit()
    else:
        QtTest.QTest.mouseClick(btn,QtCore.Qt.LeftButton)
    app.processEvents()


def respond(payload):
    print(json.dumps(payload),flush=True)


def panel(batch):
    pane = W.QWidget()
    layout = W.QGridLayout(pane)
    prompt, picture, seen, result = [W.QLabel() for _ in range(4)]
    for i, widget in enumerate((prompt,picture,seen,result)):
        layout.addWidget(widget,i,0,1,5)
    buttons = [W.QPushButton() for _ in range(10)]
    for i, button in enumerate(buttons):
        layout.addWidget(button,4+i//5,i%5)
        button.clicked.connect(lambda checked,b=button: seen.setText(b.text()))
    apply = W.QPushButton('Apply')
    layout.addWidget(apply,6,0,1,5)
    apply.clicked.connect(lambda: result.setText(seen.text()))
    pane.resize(460 if batch['touch'] else 930,430)
    pane.show()
    def set_row(row):
        prompt.setText(row['word'])
        img = QtGui.QImage(bytes(row['image']),8,8,8,QtGui.QImage.Format_Grayscale8).copy()
        picture.setPixmap(QtGui.QPixmap.fromImage(img))
        picture.setProperty('sound',row['sound'])
        seen.clear()
        result.clear()
        for b,k in zip(buttons,row['order']):
            b.setText(str(k))
        app.processEvents()
        v = picture.pixmap().toImage()
        return dict(image=[v.pixelColor(i%8,i//8).red() for i in range(64)],
                    word=prompt.text(),sound=picture.property('sound'))
    observations = [set_row(row) for row in batch['rows']]
    respond(dict(observations=observations,version=QtCore.QT_VERSION_STR))
    answers = json.loads(input())
    if len(answers)!=len(observations):
        raise ValueError('incomplete answers')
    receipts = []
    for row,obs,answer in zip(batch['rows'],observations,answers):
        if set_row(row)!=obs:
            raise ValueError('stale input')
        available = [b for b in buttons if b.text()==answer]
        if len(available)!=1:
            raise ValueError('invalid target')
        act(available[0],batch['touch'])
        act(apply,batch['touch'])
        receipts.append(result.text())
    respond(receipts)
    pane.close()


if __name__=='__main__':
    panel(json.loads(input()))
