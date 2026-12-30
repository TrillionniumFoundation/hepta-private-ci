"""Isolated Qt fixture. Only accepts program-generated draft records on stdin."""
import json
from pathlib import Path
import sqlite3
import sys
from PyQt5 import QtWidgets as w, QtCore as c, QtTest

rows=json.loads(sys.stdin.read())
app=w.QApplication(["offline draft test"])
db=Path.cwd()/"drafts.db"
cx=sqlite3.connect(str(db))
cx.execute("CREATE TABLE card(pos INTEGER PRIMARY KEY,kind INTEGER,lang INTEGER,literal BLOB)")
cx.commit()
panel=w.QWidget()
panel.setWindowTitle("Local drafts")
form=w.QFormLayout(panel)
kind=w.QComboBox()
kind.addItems(["Playlist","Restaurant","Weather","Music","Rating","Artwork","Cinema"])
lang=w.QComboBox()
lang.addItems(["EN","ZH"])
name=w.QLineEdit()
commit=w.QPushButton("Save draft")
form.addRow("Task",kind)
form.addRow("Language",lang)
form.addRow("Parameter",name)
form.addRow(commit)
panel.resize(360,220)
counter=[]


def save():
    value=(len(counter),kind.currentIndex()+1,lang.currentIndex(),name.text().encode())
    cx.execute("INSERT INTO card VALUES (?,?,?,?)",value)
    counter.append(value[0])
    name.clear()


commit.clicked.connect(save)
panel.show()
app.processEvents()
for pos,(op,cn,hexdata) in enumerate(rows):
    body=bytes.fromhex(hexdata).decode()
    if type(op)!=int or type(cn)!=int or not 1<=op<=7 or cn not in (0,1) or not 1<=len(body.encode())<=14:
        raise ValueError("draft fields")
    kind.setCurrentIndex(op-1)
    lang.setCurrentIndex(cn)
    name.setText(body)
    app.processEvents()
    pt=commit.rect().center()
    if not commit.isVisible() or panel.childAt(commit.mapTo(panel,pt)) is not commit:
        raise RuntimeError("offscreen button")
    QtTest.QTest.mouseClick(commit,c.Qt.LeftButton,pos=pt)
    app.processEvents()
    if len(counter)!=pos+1 or name.text():
        raise RuntimeError("click")
if len(counter)!=len(rows):
    raise RuntimeError("incomplete batch")
cx.commit()
panel.close()
cx.close()
cx=sqlite3.connect(str(db))
observed=[[a,b,v.hex()] for a,b,v in cx.execute("SELECT kind,lang,literal FROM card ORDER BY pos")]
cx.close()
if observed!=rows:
    raise ValueError("drafts altered")
print(json.dumps(observed))
