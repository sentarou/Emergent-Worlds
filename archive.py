"""Append-only stateframes, decision attempts and world history."""
import os
import json
import sqlite3
import time
import zlib
from pathlib import Path
import gifts
import i18n

DB = Path(os.environ.get('EW_DB',Path(__file__).with_name('alder.sqlite3'))).resolve()
MODEL = os.environ.get('EW_MODEL', 'qwen3.5:latest')


def pack(value):
    return zlib.compress(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8', 'replace'), 4)


def unpack(blob):
    return json.loads(zlib.decompress(blob))


def connect(readonly=False):
    db = sqlite3.connect(f'{DB.as_uri()}?mode=ro' if readonly else DB, uri=readonly, timeout=30)
    db.row_factory = sqlite3.Row
    return db


def initialize(db, genesis):
    db.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS worlds(
        tick INTEGER PRIMARY KEY, created REAL, state BLOB, events TEXT);
    CREATE TABLE IF NOT EXISTS frames(
        tick INTEGER, pid INTEGER, action TEXT, effect TEXT, memory TEXT, state BLOB,
        links BLOB, attempt INTEGER, PRIMARY KEY(tick,pid));
    CREATE INDEX IF NOT EXISTS past ON frames(pid,tick);
    CREATE INDEX IF NOT EXISTS actions ON frames(action,tick,pid);
    CREATE TABLE IF NOT EXISTS attempts(
        id INTEGER PRIMARY KEY, tick INTEGER, pid INTEGER, started REAL, ended REAL,
        status TEXT, request BLOB, response BLOB, error TEXT, decision BLOB);
    CREATE INDEX IF NOT EXISTS traces ON attempts(tick,pid);
    CREATE INDEX IF NOT EXISTS personal_calls ON attempts(pid,id);
    CREATE INDEX IF NOT EXISTS call_status ON attempts(status,id);
    CREATE TABLE IF NOT EXISTS ledger(
        tick INTEGER, pid INTEGER, data BLOB, PRIMARY KEY(tick,pid));
    CREATE TABLE IF NOT EXISTS names(
        id INTEGER PRIMARY KEY, tick INTEGER, subject TEXT, pid INTEGER, data BLOB);
    CREATE INDEX IF NOT EXISTS name_history ON names(subject,id);
    CREATE UNIQUE INDEX IF NOT EXISTS chosen ON attempts(tick,pid) WHERE status='accepted';
    CREATE TABLE IF NOT EXISTS health(id INTEGER PRIMARY KEY,updated REAL, note TEXT);
    CREATE TABLE IF NOT EXISTS broadcast(id INTEGER PRIMARY KEY, payload BLOB);
    """)
    gifts.initialize(db)
    with db:
        prior = db.execute('SELECT payload FROM broadcast WHERE id=1').fetchone()
        if prior:
            for slot in unpack(prior[0])['slots']:
                db.execute("UPDATE attempts SET response=? WHERE id=? AND status='running'",
                           (pack({'partial': slot['text']}), slot['id']))
            db.execute('DELETE FROM broadcast')
        db.execute("UPDATE attempts SET status='interrupted',ended=?,error='El trabajador se reinició antes de registrar la respuesta' WHERE status='running'", (time.time(),))
        if not db.execute('SELECT 1 FROM worlds LIMIT 1').fetchone():
            world, people = genesis()
            save(db, world, people, {}, {}, [f'{len(people)} colonos fundaron Alderfall.'], [])


def save(db, world, people, choices, effects, events, links, audit=None):
    tick = world['tick']
    for record in world.get('names',{}).get('records',[]):
        db.execute('INSERT INTO names(tick,subject,pid,data) VALUES(?,?,?,?)',
                   (tick,record['key'],record['pid'],pack(record)))
    db.execute("INSERT INTO worlds VALUES(?,?,?,?)", (tick, time.time(), pack(world), json.dumps(events)))
    for p in people:
        pid = p['id']
        related = [x for x in links if pid in (x['actor'], x['target'])]
        if not tick:
            aid, action = None, 'arrival'
            memory = effect = f"Me establecí en {i18n.place_label(world, p['place'])} como {i18n.label(p['role']).lower()}. {p['motivation']}"
        elif p.get('born') == tick:
            aid, action = None, 'birth'
            memory = effect = effects[pid]
        else:
            if audit is not None:
                db.execute("INSERT INTO ledger VALUES(?,?,?)", (tick, pid, pack(audit[pid])))
            aid, d = choices[pid]
            action, effect = d['action'], effects[pid]
            memory = f"{action}: {effect} Objetivo en ese momento: {d['reason']}"
        db.execute("INSERT INTO frames VALUES(?,?,?,?,?,?,?,?)",
                   (tick, pid, action, effect, memory, pack(p), pack(related), aid))


def latest(db):
    return unpack(db.execute("SELECT state FROM worlds ORDER BY tick DESC LIMIT 1").fetchone()[0])


def residents(db, tick, *, include_dead=False):
    """Return the next turn's actors, or all frames saved at this boundary."""
    rows = db.execute("SELECT state FROM frames WHERE tick=? ORDER BY pid", (tick,))
    people = (unpack(row[0]) for row in rows)
    return [p for p in people if include_dead or p.get('died') is None]


def recall(db, tick, pid):
    past = db.execute('SELECT tick,memory,action,links FROM frames WHERE pid=? AND tick<? ORDER BY tick DESC LIMIT 48',
                      (pid, tick)).fetchall()
    selected = list(past[:3])
    older = past[3:]
    if older:
        social = [r for r in older if unpack(r['links'])]
        varied = [r for r in older if r['action'] not in {s['action'] for s in selected}]
        pool = social or varied or older
        selected.append(pool[(tick + pid) % len(pool)])
    if len(past) == 48:
        first = db.execute('SELECT MIN(tick) FROM frames WHERE pid=?', (pid,)).fetchone()[0]
        span = past[-1]['tick'] - first
        if span > 0:
            remote = first + (pid * 631 + tick * 103) % span
            selected.append(db.execute('''SELECT tick,memory FROM frames WHERE pid=? AND tick<=?
                                          ORDER BY tick DESC LIMIT 1''', (pid, remote)).fetchone())
    return [{'tick': r['tick'], 'memory': r['memory'][:300]} for r in selected]
