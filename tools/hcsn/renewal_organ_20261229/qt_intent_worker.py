"""Offscreen two-slot review desk. There is no invocation/backend operation."""
import json
import os
from pathlib import Path
import sqlite3
import sys

# The only model input to this process is a stream of local widget coordinates.
LABELS = ('AddToPlaylist', 'BookRestaurant', 'GetWeather', 'PlayMusic',
          'RateBook', 'SearchCreativeWork', 'SearchScreeningEvent')
CONTROL = ('Stage', 'Cancel', 'Reset')
STATES = ('empty', 'partial', 'ready', 'staged', 'cancelled')


def require(test, why):
    if not test:
        raise RuntimeError(why)


def connect():
    require(not Path('desk.sqlite').is_symlink(), 'database')
    c = sqlite3.connect('desk.sqlite', timeout=3, isolation_level=None)
    c.executescript("""
      PRAGMA journal_mode=DELETE;
      PRAGMA synchronous=FULL;
      PRAGMA foreign_keys=ON;
      CREATE TABLE IF NOT EXISTS cards(
        card INTEGER PRIMARY KEY, rev INTEGER NOT NULL UNIQUE,
        state TEXT NOT NULL CHECK(state IN ('empty','partial','ready','staged','cancelled')),
        a INTEGER CHECK(a BETWEEN 0 AND 6), b INTEGER CHECK(b BETWEEN 0 AND 6),
        CHECK ((state IN ('empty','cancelled') AND a IS NULL AND b IS NULL) OR
               (state='partial' AND a IS NOT NULL AND b IS NULL) OR
               (state IN ('ready','staged') AND a IS NOT NULL AND b IS NOT NULL)));
      CREATE TABLE IF NOT EXISTS audit(
        rev INTEGER PRIMARY KEY, token INTEGER UNIQUE NOT NULL,
        action TEXT NOT NULL, card INTEGER REFERENCES cards(card), state TEXT, a INTEGER, b INTEGER);
      INSERT INTO cards SELECT 1,0,'empty',NULL,NULL WHERE NOT EXISTS(SELECT 1 FROM cards);
    """)
    return c


def head(c):
    return c.execute('SELECT card,rev,state,a,b FROM cards ORDER BY card DESC LIMIT 1').fetchone()


def change(c, rev, token, action):
    c.execute('BEGIN IMMEDIATE')
    try:
        card, latest, state, a, b = head(c)
        previous = c.execute('SELECT rev,action FROM audit WHERE token=?', (token,)).fetchone()
        if previous:
            return 'replayed' if previous == (rev + 1, action) else 'conflict'
        if latest != rev:
            return 'stale'
        if state in ('empty','partial') and action in LABELS:
            if a is None:
                a, state = LABELS.index(action), 'partial'
            else:
                b, state = LABELS.index(action), 'ready'
        elif action == 'Stage' and state == 'ready':
            state = 'staged'
        elif action == 'Cancel' and state in ('partial','ready','staged'):
            a, b, state = None, None, 'cancelled'
        elif action == 'Reset' and state in ('staged','cancelled'):
            card += 1
            a, b, state = None, None, 'empty'
        else:
            return 'blocked'
        if action == 'Reset':
            c.execute('INSERT INTO cards VALUES(?,?,?,?,?)', (card,rev+1,state,a,b))
        else:
            c.execute('UPDATE cards SET rev=?,state=?,a=?,b=? WHERE card=?', (rev+1,state,a,b,card))
        c.execute('INSERT INTO audit VALUES(?,?,?,?,?,?,?)', (rev+1,token,action,card,state,a,b))
        c.commit()
        return 'changed'
    finally:
        if c.in_transaction:
            c.rollback()


def start(layout):
    require(os.getenv("QT_QPA_PLATFORM")=="offscreen" and os.getcwd()==os.getenv("HOME"), "workspace")
    from PyQt5 import QtCore as Q, QtTest, QtWidgets as W
    app = W.QApplication([])
    require(app.platformName() == 'offscreen', 'renderer')
    c = connect()
    narrow = layout == 'narrow'
    pane = W.QWidget()
    pane.setWindowTitle('Intent review')
    pane.setStyleSheet("""
        QWidget{background:#f3f5f8;color:#16263a;font:14px 'DejaVu Sans';}
        QLabel#title{font-size:21px;font-weight:bold;}
        QLabel#slot{background:white;padding:8px;border-radius:4px;}
        QPushButton{border:1px solid #8a9bae;border-radius:5px;padding:7px;background:white;}
        QPushButton:disabled{color:#6d7680;background:#e8edf3;border-color:#ccd4de;}
        QPushButton#primary:enabled{background:#174f72;color:white;}""")
    outer = W.QVBoxLayout(pane)
    outer.setContentsMargins(14,14,14,14)
    title = W.QLabel('Intent review')
    title.setObjectName('title')
    outer.addWidget(title)
    outer.addWidget(W.QLabel('Local drafts only  /  Offline'))
    grid = W.QGridLayout()
    outer.addLayout(grid)
    buttons, slots, signals = [], [], []
    click = {}
    def make_button(name):
        btn = W.QPushButton(name)
        btn.setMinimumHeight(34)
        # Read the actual clicked button in the slot.
        def receive(checked=False):
            try:
                signals.append(change(c, click['rev'], click['token'], btn.text()))
            except Exception:
                signals.append('error')
        btn.clicked.connect(receive)
        buttons.append(btn)
        return btn
    for i in range(7):
        grid.addWidget(make_button(LABELS[i]), i if narrow else i//3, 0 if narrow else i%3)
    for i in range(2):
        slot = W.QLabel()
        slot.setObjectName('slot')
        slots.append(slot)
        outer.addWidget(slot)
    status = W.QLabel()
    outer.addWidget(status)
    bar = W.QHBoxLayout()
    for name in CONTROL:
        btn = make_button(name)
        if name == 'Stage':
            btn.setObjectName('primary')
        bar.addWidget(btn)
    outer.addLayout(bar)
    pane.setFixedSize(352 if narrow else 884, 640 if narrow else 446)
    pane.show()
    app.processEvents()
    def screen():
        card, rev, state, a, b = head(c)
        require(state in STATES, 'state')
        # Each fresh card changes the permutation. Coordinates cannot be hard-coded.
        for i, btn in enumerate(buttons[:7]):
            btn.setText(LABELS[(3*i+card+int(narrow)*2)%7])
            btn.setEnabled(state in ('empty','partial'))
        for btn, enabled in zip(buttons[7:], (state == 'ready', state in ('partial','ready','staged'),
                                             state in ('staged','cancelled'))):
            btn.setEnabled(enabled)
        for i, label in enumerate((a,b)):
            slots[i].setText(str(i+1)+'. '+('Empty' if label is None else LABELS[label]))
        status.setText('Draft %d  /  Revision %d  /  %s' % (card,rev,state))
        app.processEvents()
        shown = []
        for btn in buttons:
            pt = btn.mapTo(pane,btn.rect().center())
            require(btn.isVisible() and pane.childAt(pt) is btn and pane.rect().contains(btn.geometry())
                    and btn.fontMetrics().horizontalAdvance(btn.text()) <= btn.width()-14, 'hitbox or clip')
            shown.append([btn.text(),pt.x(),pt.y(),btn.isEnabled()])
        require(all(w.isVisible() and w.fontMetrics().horizontalAdvance(w.text()) <= w.width()-16
                    for w in slots+[status]), 'readback clip')
        return dict(controls=shown,slots=[s.text() for s in slots],status=status.text(),
                    geometry=[pane.width(),pane.height()])
    def perform(payload):
        if payload == {'op':'read'}:
            return 'read',0
        if type(payload) is not dict or set(payload) != {'op','rev','token','x','y'} or payload['op']!='click':
            return 'invalid',0
        if any(type(payload[k]) is not int or not 0<=payload[k]<2**60 for k in ('rev','token','x','y')):
            return 'invalid',0
        if not payload['token'] or payload['x']>=pane.width() or payload['y']>=pane.height():
            return 'invalid',0
        pt = Q.QPoint(payload['x'],payload['y'])
        target = pane.childAt(pt)
        if target not in buttons or not target.isVisible() or pt != target.mapTo(pane,target.rect().center()):
            return 'invalid',0
        if not target.isEnabled():
            return 'blocked',0
        click.update(payload)
        signals.clear()
        QtTest.QTest.mouseClick(target,Q.Qt.LeftButton,pos=target.mapFrom(pane,pt))
        app.processEvents()
        require(len(signals)==1 and signals[0]!='error', 'button signal')
        return signals[0],1
    def emit(out):
        print(json.dumps(out,separators=(',',':')),flush=True)
    emit(dict(screen=screen(), qt=Q.QT_VERSION_STR, pyqt=Q.PYQT_VERSION_STR, sqlite=sqlite3.sqlite_version,
              renderer=app.platformName()))
    while True:
        raw = sys.stdin.buffer.readline(2049)
        if not raw:
            break
        require(len(raw)<=2048 and raw.endswith(b'\n'),'protocol')
        try:
            request = json.loads(raw)
        except (UnicodeError,ValueError):
            request = None
        disposition,n = perform(request)
        emit(dict(event=disposition,clicked=n,screen=screen()))
    pane.close()
    c.close()


if __name__=='__main__':
    require(len(sys.argv)==2 and sys.argv[1] in ('desktop','narrow'), 'layout')
    start(sys.argv[1])
