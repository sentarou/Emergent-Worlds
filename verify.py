"""Replay actual recorded choices and compare every resulting stateframe."""
import argparse
import json
import archive as store
import society
import gifts


def _decisions(db, tick, people):
    decisions, attempts = {}, {}
    for row in db.execute("""SELECT id,pid,decision,response FROM attempts
                             WHERE status='accepted' AND tick=?""", (tick,)):
        d = store.unpack(row['decision'])
        raw = store.unpack(row['response'])['choices'][0]['message']['content']
        if {k: v.strip() for k, v in json.loads(raw).items()} != d:
            raise ValueError(f"Turn {tick} decision differs from model response")
        decisions[row['pid']] = d
        attempts[row['pid']] = row['id']
    if set(decisions) != {p['id'] for p in people}:
        raise ValueError(f'Turn {tick} accepted calls do not match the living population')
    return decisions, attempts


def _verify_frames(db, tick, people, decisions, attempts, effects, links, strict):
    frames = {r['pid']: r for r in db.execute("SELECT * FROM frames WHERE tick=?", (tick,))}
    if set(frames) != {p['id'] for p in people}:
        raise ValueError(f'Turn {tick} frame IDs differ from the settled population')
    for p in people:
        pid = p['id']
        row = frames[pid]
        if p != store.unpack(row['state']):
            raise ValueError(f'Turn {tick} state mismatch for resident {pid}')
        if p.get('born') == tick:
            action, memory = 'birth', effects[pid]
        else:
            d = decisions[pid]
            action = d['action']
            memory = f"{action}: {row['effect']} Objetivo en ese momento: {d['reason']}"
        if (row['attempt'], row['action'], row['memory']) != (attempts.get(pid), action, memory):
            raise ValueError(f'Turn {tick} decision or memory mismatch for resident {pid}')
        if strict and row['effect'] != effects[pid]:
            raise ValueError(f'Turn {tick} effect mismatch for resident {pid}')
        related = [link for link in links if pid in (link['actor'], link['target'])]
        if related != store.unpack(row['links']):
            raise ValueError(f'Turn {tick} interactions mismatch for resident {pid}')


def verify(db, start=1, backfill=False):
    last = store.latest(db)['tick']
    for tick in range(start, last + 1):
        people = store.residents(db, tick - 1)
        prior_row, saved = db.execute(
            "SELECT state,events FROM worlds WHERE tick IN (?,?) ORDER BY tick", (tick - 1, tick))
        prior, expected = store.unpack(prior_row['state']), store.unpack(saved['state'])
        decisions, attempts = _decisions(db, tick, people)
        audit = {}
        activating = 'life' not in prior and 'life' in expected
        effects, events, links = society.resolve(
            prior, people, decisions, audit, enable='civ' in expected,
            registry='names' in expected, expansion='lands' in expected, survival=activating,
            employment='employment' in expected)
        receipts = gifts.replay(db, prior, people, events)
        if activating:
            gifts.announce(db, prior, events)
        gifts.remember(receipts, effects)
        if prior != expected:
            raise ValueError(f'Turn {tick} does not reproduce the saved world')
        if json.loads(saved['events']) != events:
            raise ValueError(f'Turn {tick} events mismatch')
        _verify_frames(db, tick, people, decisions, attempts, effects, links,
                       strict='life' in expected or bool(receipts))
        existing = {r[0]: store.unpack(r[1]) for r in db.execute(
            'SELECT pid,data FROM ledger WHERE tick=?', (tick,))}
        if existing != audit and (existing or ('life' in expected and not backfill)):
            raise ValueError(f'Turn {tick} ledger mismatch')
        if backfill and not existing:
            with db:
                db.executemany('INSERT INTO ledger VALUES(?,?,?)',
                               [(tick,pid,store.pack(entry)) for pid,entry in audit.items()])
        print(f'Turn {tick}: {len(decisions)} decisions, {len(people)} personal stateframes and world verified')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--backfill',action='store_true')
    parser.add_argument('--start',type=int,default=1)
    args=parser.parse_args()
    verify(store.connect(not args.backfill),args.start,args.backfill)
