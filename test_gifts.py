"""Exercise real SQLite transactions and settlements using isolated, temporary worlds."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import archive
import gifts
import society


class GiftTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve() / "test.sqlite3"
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        archive.initialize(self.db, society.genesis)
        gifts.initialize(self.db)

    def boundary(self):
        w = archive.latest(self.db)
        people = archive.residents(self.db, w["tick"])
        decisions = {p["id"]: dict(action="rest", reason="Recover.") for p in people}
        effects, events, links = society.resolve(w, people, decisions, enable=True,
                                                 registry=True, expansion=True)
        choices = {pid: (None, d) for pid, d in decisions.items()}
        return w, people, events, effects, links, choices

    def commit(self):
        w, people, events, effects, links, choices = self.boundary()
        with self.db:
            receipts = gifts.apply(self.db, w, people, events)
            gifts.remember(receipts, effects)
            archive.save(self.db, w, people, choices, effects, events, links)
        return receipts

    def test_legacy_database_and_idle_frames_unchanged(self):
        w, people, events, effects, *_ = self.boundary()
        original = deepcopy((w, people, events, effects))
        with closing(sqlite3.connect(":memory:")) as legacy:
            legacy.execute("PRAGMA query_only=ON")
            self.assertEqual(gifts.history(legacy), [])
            self.assertEqual(gifts.at_turn(legacy, 1), [])
            self.assertEqual(gifts.replay(legacy, w, people, events), [])
        with self.db:
            self.assertEqual(gifts.apply(self.db, w, people, events), [])
            gifts.remember([], effects)
        self.assertEqual((w, people, events, effects), original)

    def test_validation_is_strict_and_limited_to_the_two_resource_lists(self):
        bad = [
            ("id", "coins", 2, 1), ("id", "energy", 2, None),
            ("id", "wood", 2, 4), ("id", "food", 1, 101),
            ("id", "food", 1, 2**63), ("id", "food", 1, -1),
            ("id", "food", 1, 0), ("id", "food", 1, True),
            ("id", "food", 1, "3"), ("id", ["food"], 1, 1),
            ("", "food", 1, 1), ("long" * 50, "food", 1, None),
            ("bad id", "food", 1, None), (None, "food", 1, None),
        ]
        for amount in [None, True, False, "20", 3.0, 1001, -5, 0, 2**70]:
            bad.append(("id", "food", amount, None))
        for params in bad:
            with self.subTest(params=params), self.assertRaises(ValueError):
                gifts.enqueue(self.db, *params)
        self.assertEqual(gifts.history(self.db), [])

    def test_schema_upgrade_preserves_old_and_pending_receipts_and_allows_new_ids(self):
        self.db.executescript("""
            DROP TABLE gifts;
            CREATE TABLE gifts(
                id INTEGER PRIMARY KEY, request_id TEXT NOT NULL UNIQUE,
                resource TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount BETWEEN 1 AND 1000),
                pid INTEGER CHECK(pid BETWEEN 1 AND 100), requested_tick INTEGER NOT NULL,
                tick INTEGER CHECK(tick > requested_tick), prior INTEGER, result INTEGER,
                credited INTEGER, detail TEXT NOT NULL DEFAULT '',
                CHECK(credited BETWEEN 0 AND amount AND result = prior + credited));
            CREATE INDEX gift_turn ON gifts(tick,id);
            INSERT INTO gifts VALUES(6,'old','food',1,2,0,1,3,4,1,'Original event.');
            INSERT INTO gifts VALUES(9,'pending','food',1,4,1,NULL,NULL,NULL,NULL,'');
        """)
        old = self.db.execute("SELECT * FROM gifts ORDER BY id").fetchall()
        with self.db:
            self.db.execute("BEGIN")
            gifts.initialize(self.db)
            self.assertTrue(self.db.in_transaction)
            self.db.rollback()
        self.assertIn("BETWEEN 1 AND 100)", self.db.execute(
            "SELECT sql FROM sqlite_master WHERE name='gifts'").fetchone()[0])
        gifts.initialize(self.db)
        gifts.initialize(self.db)
        self.assertEqual(old, self.db.execute("SELECT * FROM gifts ORDER BY id").fetchall())
        self.assertTrue(self.db.execute("SELECT 1 FROM sqlite_master WHERE name='gift_turn'").fetchone())
        w, people, events, effects, links, choices = self.boundary()
        child = dict(people[0], id=193, born=1, name="New resident", energy=10)
        people.append(child)
        effects[193] = "Born."
        with self.db:
            archive.save(self.db, w, people, choices, effects, events, links)
            new = gifts.enqueue(self.db, "child", "energy", 30, 193)
            self.assertEqual(new["id"], 10)
            self.assertEqual(gifts.enqueue(self.db, "old", "food", 1, 2)["detail"], "Original event.")
            w["tick"] = 2
            records = gifts.apply(self.db, w, people, events)
        self.assertEqual([r["id"] for r in records], [9, 10])
        self.assertEqual(child["energy"], 40)

    def test_death_prevents_delivery_and_new_grants_but_preserves_retries(self):
        args = ("personal", "energy", 20, 1)
        w, people, events, effects, links, choices = self.boundary()
        people[0].update(died=w["tick"], energy=5)
        original = deepcopy((w, people, events, effects))
        with self.db:
            gifts.enqueue(self.db, *args)
            receipt, = gifts.apply(self.db, w, people, events)
            gifts.remember([receipt], effects)
            archive.save(self.db, w, people, choices, effects, events, links)
        self.assertEqual(receipt["status"], "unapplied")
        self.assertEqual((receipt["applied"], receipt["overflow"]), (0, 0))
        self.assertEqual((receipt["before"], receipt["after"]), (None, None))
        self.assertIn("murió", receipt["detail"])
        self.assertEqual((w, people, effects), (original[0], original[1], original[3]))
        self.assertEqual(events, original[2] + [receipt["detail"]])
        with self.db:
            self.assertEqual(gifts.enqueue(self.db, *args), receipt)
        with self.assertRaisesRegex(ValueError, "vivo"), self.db:
            gifts.enqueue(self.db, "new", "food", 1, 1)
        self.assertEqual(gifts.history(self.db), [receipt])
        for roster in [people, people[1:]]:
            replay_events = original[2].copy()
            self.assertEqual(gifts.replay(self.db, w, roster, replay_events), [receipt])
            self.assertEqual(replay_events, events)
        people[0].pop("died")
        with self.assertRaisesRegex(ValueError, "reprodujo"):
            gifts.replay(self.db, w, people, [])

    def test_emergency_source_redaction_replay_and_announcement_use_actual_credit(self):
        prefix = "gods.emergency.food.example."
        world = dict(tick=1, food=50, pantry_capacity=650, life={})
        events = []
        with self.db:
            pending = gifts.enqueue(self.db, prefix+"private-a", "food", 700)
            self.assertEqual(pending["source"], "gods")
            gifts.announce(self.db, world, events)
            self.assertEqual((world["life"], events), ({}, []))
            first, = gifts.apply(self.db, world, [], events)
            gifts.enqueue(self.db, prefix+"private-b", "food", 400)
            gifts.enqueue(self.db, "ordinary", "food", 20)
            world.update(tick=2, food=0)
            second, ordinary = gifts.apply(self.db, world, [], events)
            gifts.enqueue(self.db, prefix+"private-c", "food", 30)
        with closing(sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)) as db:
            records = gifts.history(db)
            self.assertEqual([g["source"] for g in records], ["gods", "owner", "gods", "gods"])
            self.assertEqual(gifts.at_turn(db, 1), [first])
            replay = dict(tick=1, food=50, pantry_capacity=650, life={})
            prior_events = []
            self.assertEqual(gifts.replay(db, replay, [], prior_events), [first])
            self.assertEqual(prior_events, ["El regalo del propietario #1 añadió 600 comida a la despensa. 100 excedió la capacidad."])
            gifts.announce(db, replay, prior_events)
            self.assertIn("600 raciones de comida de emergencia", replay["life"]["aid"])
            self.assertNotIn("#2", replay["life"]["aid"])
            replay.update(tick=2, food=0, life={})
            self.assertEqual(gifts.replay(db, replay, [], []), [second, ordinary])
            gifts.announce(db, world, events)
            gifts.announce(db, world, events)
            gifts.announce(db, replay, [])
            self.assertEqual(world, replay)
            self.assertEqual(world["food"], 420)
            aid = world["life"]["aid"]
            self.assertIn("Los dioses regalaron 1000 raciones de comida de emergencia", aid)
            self.assertIn("el regalo #1 añadió 600 en el turno 1", aid)
            self.assertIn("el regalo #2 añadió 400 en el turno 2", aid)
            self.assertEqual(events.count(aid), 1)
            self.assertNotIn(prefix, json.dumps([pending, records, world, events]))
            self.assertEqual(db.total_changes, 0)

    def test_retry_before_and_after_settlement_and_private_key_redaction(self):
        intent = ("private-key_1.2:3", "wood", 17)
        with self.db:
            first = gifts.enqueue(self.db, *intent)
            self.assertEqual(gifts.enqueue(self.db, *intent), first)
        self.assertEqual((first["requested_tick"], first["tick"], first["status"]),
                         (0, None, "pending"))
        self.assertEqual(archive.latest(self.db)["wood"], 46)
        with self.assertRaises(ValueError), self.db:
            gifts.enqueue(self.db, intent[0], "wood", 18)
        delivered, = self.commit()
        with self.db:
            self.assertEqual(gifts.enqueue(self.db, *intent), delivered)
        self.assertEqual((delivered["status"], delivered["tick"]), ("applied", 1))
        self.assertEqual((delivered["before"], delivered["after"]), (46, 63))
        self.assertEqual(self.commit(), [])
        self.assertEqual(archive.latest(self.db)["wood"], 63)
        self.assertEqual(gifts.history(self.db), [delivered])
        public = json.dumps([first, delivered, gifts.history(self.db), gifts.at_turn(self.db, 1)])
        self.assertNotIn(intent[0], public)
        self.assertNotIn("request_id", public)

    def test_all_capacity_limits_and_queue_order(self):
        w, people, events, effects, *_ = self.boundary()
        w.update(wood=991, stone=999, food=618, pantry_capacity=620)
        w["civ"].update(metal=495, power=500, parts=0)
        people[0].update(food=6, energy=82)
        original = deepcopy((w, people, events))
        grants = [
            ("wood", 6, None), ("wood", 9, None), ("stone", 8, None),
            ("food", 10, None), ("metal", 4, None), ("power", 1, None),
            ("parts", 600, None), ("food", 3, 1), ("energy", 10, 1), ("energy", 10, 1),
        ]
        with self.db:
            for i, grant in enumerate(grants):
                gifts.enqueue(self.db, str(i), *grant)
            receipts = gifts.apply(self.db, w, people, events)
            self.assertEqual(gifts.apply(self.db, w, people, events), [])
        self.assertEqual([r["applied"] for r in receipts], [6, 3, 1, 2, 4, 0, 500, 1, 10, 8])
        self.assertEqual([r["overflow"] for r in receipts], [0, 6, 7, 8, 0, 1, 100, 2, 0, 2])
        self.assertEqual(receipts[1]["before"], receipts[0]["after"])
        self.assertEqual((w["food"], w["wood"], w["stone"]), (620, 1000, 1000))
        self.assertEqual((people[0]["food"], people[0]["energy"]), (7, 100))
        self.assertEqual(people[1:], original[1][1:])
        self.assertEqual(events[len(original[2]):], [r["detail"] for r in receipts])
        unaffected = effects[2]
        gifts.remember(receipts, effects)
        self.assertIn("18 energía", effects[1])
        self.assertIn("1 comida", effects[1])
        self.assertEqual(effects[2], unaffected)

    def test_rollback_restores_pending_intent_and_saved_frames(self):
        with self.db:
            gifts.enqueue(self.db, "recover", "food", 7, 17)
        w, people, events, effects, links, choices = self.boundary()
        with self.assertRaisesRegex(RuntimeError, "interrupted"), self.db:
            gifts.apply(self.db, w, people, events)
            archive.save(self.db, w, people, choices, effects, events, links)
            raise RuntimeError("interrupted")
        self.assertEqual(archive.latest(self.db)["tick"], 0)
        self.assertEqual(gifts.history(self.db)[0]["status"], "pending")
        gifts.initialize(self.db)
        receipt, = self.commit()
        self.assertEqual(receipt["after"], 7)
        self.assertEqual(archive.residents(self.db, 1)[16]["food"], 7)
        self.assertIn("Los regalos del propietario", archive.recall(self.db, 2, 17)[0]["memory"])
        self.assertNotIn("Los regalos del propietario", archive.recall(self.db, 2, 18)[0]["memory"])

    def test_read_only_replay_order_pagination_and_person_filter(self):
        w, people, events, *_ = self.boundary()
        with self.db:
            gifts.enqueue(self.db, "public", "stone", 10)
            gifts.enqueue(self.db, "alice", "food", 2, 1)
            gifts.enqueue(self.db, "bob", "energy", 20, 2)
        receipts = self.commit()
        with self.db:
            next_gift = gifts.enqueue(self.db, "later", "stone", 50)
        self.assertEqual(next_gift["requested_tick"], 1)
        with closing(sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)) as ro:
            self.assertEqual(gifts.at_turn(ro, 1, 1), receipts[:2])
            self.assertEqual(gifts.at_turn(ro, 1, 2), [receipts[0], receipts[2]])
            self.assertEqual(gifts.at_turn(ro, 1, 3), receipts[:1])
            self.assertEqual(gifts.at_turn(ro, 2), [])
            first = gifts.history(ro, limit=2)
            second = gifts.history(ro, limit=2, before=first[-1]["id"])
            self.assertEqual(first + second, [next_gift, *reversed(receipts)])
            self.assertEqual(gifts.replay(ro, w, people, events), receipts)
            self.assertEqual(archive.latest(self.db), w)
            self.assertEqual(archive.residents(self.db, 1), people)
            saved = ro.execute("SELECT events FROM worlds WHERE tick=1").fetchone()[0]
            self.assertEqual(events, json.loads(saved))
            self.assertEqual(ro.total_changes, 0)

    def test_cutoff_between_an_observer_request_and_world_commit(self):
        w, people, events, effects, links, choices = self.boundary()
        with closing(sqlite3.connect(self.path, timeout=0)) as owner:
            with self.db:
                self.assertEqual(gifts.apply(self.db, w, people, events), [])
                with self.assertRaises(sqlite3.OperationalError), owner:
                    gifts.enqueue(owner, "concurrent", "food", 4)
                archive.save(self.db, w, people, choices, effects, events, links)
            with owner:
                record = gifts.enqueue(owner, "concurrent", "food", 4)
            self.assertEqual(record["requested_tick"], 1)
            self.assertEqual(gifts.at_turn(owner, 1), [])
            delivered, = self.commit()
            self.assertEqual(delivered["tick"], 2)


if __name__ == "__main__":
    unittest.main()
