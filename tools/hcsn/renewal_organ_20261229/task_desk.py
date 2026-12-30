"""Offline synthetic Qt form round trip. Python >=3.11, PyQt5 and SQLite
serialize/deserialize. stdin JSON array -> stdout independently recovered array.
Use only invented fixture values. No endpoint resolution or dispatch.
"""
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile


def check(ok):
    if not ok:
        raise ValueError('fixture check')


def unique(pairs):
    d={}
    for k,v in pairs:
        check(k not in d)
        d[k]=v
    return d


def decode(raw):
    records=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
    check(type(records) is list)
    for row in records:
        check(type(row) is dict and row.keys()=={'service','method','parameters'})
        fields=row['parameters']
        check(type(fields) is dict)
        for text in (row['service'],row['method'],*fields,*fields.values()):
            check(type(text) is str)
            text.encode('utf-8')  # reject lone surrogate code points before Qt
    return records


def isolate(tmp):
    for name in tuple(os.environ):
        if name.startswith(('QT_','QML','XDG_','DBUS_','GTK_')) or name in (
                'DISPLAY','WAYLAND_DISPLAY','SESSION_MANAGER','XAUTHORITY'):
            del os.environ[name]
    for key in ('HOME','XDG_RUNTIME_DIR','XDG_CONFIG_HOME','XDG_DATA_HOME',
                'XDG_CACHE_HOME','TMPDIR','TMP','TEMP'):
        os.environ[key]=tmp
    os.environ.update(QT_QPA_PLATFORM='offscreen',QT_ACCESSIBILITY='0',
                      QT_LINUX_ACCESSIBILITY_ALWAYS_ON='0',QT_IM_MODULE='none')


def submit_to_memory(rows):
    from PyQt5 import QtCore as c, QtTest, QtWidgets as w
    w.QApplication.setDesktopSettingsAware(False)
    app=w.QApplication(['task-desk','-platform','offscreen','-style','Fusion'])
    check(app.platformName()=='offscreen')
    connection=sqlite3.connect(':memory:')
    connection.executescript("""
        PRAGMA temp_store=MEMORY;
        PRAGMA journal_mode=MEMORY;
        PRAGMA foreign_keys=ON;
        CREATE TABLE task(pos INTEGER PRIMARY KEY,service TEXT NOT NULL,method TEXT NOT NULL);
        CREATE TABLE field(task_id INTEGER NOT NULL REFERENCES task(pos),seq INTEGER NOT NULL,
            name TEXT NOT NULL,value TEXT NOT NULL,PRIMARY KEY(task_id,seq),UNIQUE(task_id,name));
    """)
    window=w.QWidget()
    window.setWindowTitle('本地合成表单 / Offline fixture')
    layout=w.QFormLayout(window)
    layout.setSizeConstraint(w.QLayout.SetNoConstraint)
    service=w.QLineEdit()
    method=w.QLineEdit()
    table=w.QTableWidget(0,2)
    table.setHorizontalHeaderLabels(['字段 / Field','值 / Value'])
    table.horizontalHeader().setSectionResizeMode(w.QHeaderView.Stretch)
    button=w.QPushButton('保存到内存 / Save locally')
    layout.addRow('服务 / Service',service)
    layout.addRow('方法 / Method',method)
    layout.addRow(table)
    layout.addRow(button)
    window.resize(660,440)
    clicks=0
    failed=False

    def save():
        nonlocal clicks,failed
        # This callback reads the widgets only. It has no record argument.
        try:
            with connection:
                connection.execute('INSERT INTO task VALUES (?,?,?)',
                                   (clicks,service.text(),method.text()))
                for i in range(table.rowCount()):
                    k=table.cellWidget(i,0).text()
                    v=table.cellWidget(i,1).text()
                    connection.execute('INSERT INTO field VALUES (?,?,?,?)',(clicks,i,k,v))
            service.clear()
            method.clear()
            table.setRowCount(0)
            clicks+=1
        except Exception:
            failed=True   # do not propagate exceptions through a Qt callback

    def fill(editor,s):
        editor.setMaxLength(max(32767,len(s.encode('utf-16-le'))//2))
        editor.setText(s)
        check(editor.text()==s)

    button.clicked.connect(save)
    window.show()
    app.processEvents()
    try:
        for pos,row in enumerate(rows):
            fill(service,row['service'])
            fill(method,row['method'])
            table.setRowCount(len(row['parameters']))
            for r,pair in enumerate(row['parameters'].items()):
                for col,s in enumerate(pair):
                    editor=w.QLineEdit()
                    table.setCellWidget(r,col,editor)
                    fill(editor,s)
            app.processEvents()
            pt=button.rect().center()
            check(button.isVisible() and button.isEnabled() and
                  window.childAt(button.mapTo(window,pt)) is button)
            QtTest.QTest.mouseClick(button,c.Qt.LeftButton,pos=pt)
            app.processEvents()
            check(not failed and clicks==pos+1 and not service.text() and not method.text()
                  and table.rowCount()==0)
        check(clicks==len(rows))
        connection.commit()
        return connection.serialize()
    finally:
        button.clicked.disconnect(save)
        window.close()
        app.processEvents()
        connection.close()
        app.quit()


def reopen(image):
    db=sqlite3.connect(':memory:')
    try:
        db.deserialize(image)
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('PRAGMA query_only=ON')
        check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)])
        check(not db.execute('PRAGMA foreign_key_check').fetchall())
        result=[]
        for pos,service,method in db.execute('SELECT pos,service,method FROM task ORDER BY pos'):
            check(pos==len(result))
            result.append(dict(service=service,method=method,parameters={}))
        for pos,seq,key,value in db.execute(
                'SELECT task_id,seq,name,value FROM field ORDER BY task_id,seq'):
            check(0<=pos<len(result))
            dst=result[pos]['parameters']
            check(seq==len(dst) and key not in dst)
            dst[key]=value
        return result
    finally:
        db.close()


def roundtrip(rows):
    with tempfile.TemporaryDirectory(prefix='.task-desk-',dir=Path.cwd()) as scratch:
        isolate(scratch)
        image=submit_to_memory(rows)
        restored=reopen(image)
        check(len(restored)==len(rows))
        for x,y in zip(rows,restored,strict=True):
            check(x['service']==y['service'] and x['method']==y['method'] and
                  list(x['parameters'].items())==list(y['parameters'].items()))
        return restored


def main():
    try:
        records=decode(sys.stdin.buffer.read())
        observed=roundtrip(records)
        output=json.dumps(observed,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    except Exception as exc:
        sys.stderr.write('task_desk failed ('+type(exc).__name__+')\n')
        return 1
    sys.stdout.buffer.write(output.encode('utf-8')+b'\n')
    return 0


if __name__=='__main__':
    sys.exit(main())
