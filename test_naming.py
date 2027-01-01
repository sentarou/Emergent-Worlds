"""Naming tests use real settlement and legal opportunities, without live inference."""
from copy import deepcopy
import json
import sqlite3
import unittest

import archive
import naming
import observer
import society


def choice(action, speech="", reason="This honors my neighbors."):
    return dict(action=action, speech=speech, reason=reason)


class NamingTests(unittest.TestCase):
    def setUp(self):
        self.w, self.people = society.genesis()
        naming.begin(self.w, self.people)
        self.names = self.w["names"]

    def ids(self, action, key=None):
        eligible = []
        for p in self.people:
            opts = naming.options(self.w, self.people, p)
            if action in opts and (key is None or opts[action][1] == key):
                eligible.append(p["id"])
        return eligible

    def advance(self, overrides=None):
        d = {p["id"]: choice("rest") for p in self.people}
        d.update(overrides or {})
        audit = {}
        effects, events, _ = society.resolve(self.w, self.people, d, audit)
        return effects, events, audit

    def nominate(self):
        pid, = self.ids("propose", "Alderfall")
        self.advance({pid: choice("propose", "New Harbor")})
        self.assertEqual(self.names["labels"]["Alderfall"], "Alderfall")
        self.assertNotIn(pid, self.ids("support"))
        return pid

    def test_legacy_and_voluntary_participation(self):
        w, residents = society.genesis()
        self.assertEqual(naming.options(w, residents, residents[0]), {})
        self.assertEqual(naming.display(w, "Alderfall"), "Alderfall")
        initial = [p["name"] for p in residents]
        d = {p["id"]: choice("rest") for p in residents}
        society.resolve(w, residents, d)
        self.assertNotIn("names", w)
        society.resolve(w, residents, d, registry=True)
        self.assertEqual([p["name"] for p in residents], initial)
        self.assertEqual([p["original_name"] for p in residents], initial)
        self.assertTrue(all(k == v for k, v in w["names"]["labels"].items()))
        self.assertEqual(len(self.ids("rename")), 2)
        first = self.ids("rename")
        self.advance()
        self.assertFalse(set(first) & set(self.ids("rename")))
        self.assertEqual(self.names["records"], [])
        self.assertEqual([p["name"] for p in self.people], initial)

    def test_personal_identity_and_former_names_stay_reserved(self):
        pid, other = self.ids("rename")
        p = self.people[pid - 1]
        original = p["name"]
        effects, events, audit = self.advance({pid: choice("rename", "Éla O’Dell"),
                                               other: choice("rename", "Éla Rivers")})
        self.assertEqual(p["name"], "Éla O’Dell")
        self.assertEqual(p["original_name"], original)
        self.assertEqual(p["former_names"], [original])
        self.assertEqual(audit[pid]["naming"]["key"], f"person:{pid}")
        self.assertEqual(audit[pid]["naming"]["status"], "accepted")
        self.assertEqual(audit[other]["naming"]["status"], "failed")
        self.assertIn(p["name"], effects[pid])
        self.assertTrue(any(original in e and p["name"] in e for e in events))
        self.assertNotIn(p["name"], self.names["labels"])
        actor = self.ids("rename")[0]
        self.advance({actor: choice("rename", original.swapcase())})
        self.assertEqual(self.names["records"][0]["status"], "failed")
        self.advance()
        self.assertEqual(self.names["records"], [])
        naming.begin(self.w, self.people)
        self.assertEqual(p["former_names"], [original])

    def test_invalid_names_and_unexplained_requests(self):
        for name, why in [("", "Empty"), ("<script>", "Markup"), ("One Two Three Four Five", "Long"),
                          ("Harbor", "Reserved"), ("Zephyr", ""), ("123", "Digits")]:
            actor = self.ids("rename")[0]
            p = self.people[actor - 1]
            self.advance({actor: choice("rename", name, why)})
            self.assertEqual(self.names["records"][0]["status"], "failed")
            self.assertEqual(p["name"], p["original_name"])

    def test_majority_counts_all_same_shift_votes_and_replays(self):
        author = self.nominate()
        voters = self.ids("support")
        votes = {pid: choice("support" if i < 5 else "oppose")
                 for i, pid in enumerate(voters[:10])}
        self.advance(votes)
        self.assertIn("Alderfall", self.names["pending"])
        self.assertEqual(self.names["pending"]["Alderfall"]["yes"], voters[:5])
        self.assertEqual(self.names["pending"]["Alderfall"]["no"], voters[5:10])
        voter = self.ids("support")[0]
        w, residents = json.loads(json.dumps([self.w, self.people], sort_keys=True))
        effects, _, audit = self.advance({voter: choice("support")})
        self.assertFalse(self.names["pending"])
        self.assertEqual(self.names["labels"]["Alderfall"], "New Harbor")
        self.assertEqual(audit[voter]["naming"]["status"], "support")
        vote, outcome = self.names["records"]
        self.assertEqual((vote["pid"], vote["proposer"]), (voter, author))
        self.assertEqual((outcome["tick"], outcome["origin"]), (3, 1))
        self.assertEqual((outcome["yes"], outcome["no"]), (6, 5))
        self.assertEqual(outcome["status"], "accepted")
        self.assertIn("New Harbor", effects[author])
        replay = {p["id"]: choice("support" if p["id"] == voter else "rest")
                  for p in reversed(residents)}
        society.resolve(w, residents, replay)
        self.assertEqual((self.w, self.people), (w, residents))

    def test_rejection_and_expiry_leave_labels_untouched(self):
        self.nominate()
        self.advance({pid: choice("oppose") for pid in self.ids("oppose")[:5]})
        self.assertEqual(self.names["records"][-1]["status"], "rejected")
        self.assertEqual(self.names["labels"]["Alderfall"], "Alderfall")
        self.assertFalse(self.names["pending"])
        actor = self.ids("propose")[0]
        self.advance({actor: choice("propose", "Old Ash")})
        voter = self.ids("support")[0]
        self.advance({voter: choice("support")})
        for _ in range(naming.VOTING_SHIFTS - 1):
            self.assertNotIn(voter, self.ids("oppose"))
            self.advance()
        expired, = self.names["records"]
        self.assertEqual(expired["status"], "expired")
        self.assertEqual(expired["yes"], 1)
        self.assertEqual(self.names["labels"][expired["key"]], expired["old"])

    def test_catalog_respects_foundings_discoveries_and_crafted_tools(self):
        w, people = society.genesis()
        w["lands"] = {"Alderfall": {"founded": 0}, "Sunreach": {"founded": None}}
        people[0]["tool"] = {"name": "Stone kit"}
        naming.begin(w, people)
        self.assertIn("Canales", w["names"]["labels"])
        self.assertIn("Sunreach", w["names"]["labels"])
        self.assertIn("Stone kit", w["names"]["labels"])

        def offered():
            targets = set()
            for t in range(50):
                w["tick"] = t
                for p in people:
                    opts = naming.options(w, people, p)
                    if "propose" in opts:
                        targets.add(opts["propose"][1])
            return targets

        self.assertFalse({"Canales", "Sunreach"} & offered())
        w["lands"]["Sunreach"]["founded"] = 1
        w["civ"] = {"known": {"canals": {"tick": 1}}}
        self.assertTrue({"Canales", "Sunreach", "Stone kit"} <= offered())

    def test_display_replaces_whole_public_tokens_only_once(self):
        self.names["labels"].update({"Harbor": "New Harbor", "Equal shares": "Free food"})
        source = "Harbor's Harborfolk voted for Equal shares in New Harbor."
        shown = "New Harbor's Harborfolk voted for Free food in New Harbor."
        self.assertEqual(naming.display(self.w, source), shown)
        self.assertEqual(naming.display(self.w, shown), shown)
        self.assertIn("Equal shares", self.w["votes"])
        self.assertIn("Harbor", self.w["stocks"])

    def test_browser_history_survives_after_current_records_reset(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        archive.initialize(db, lambda: (self.w, self.people))
        actor = self.ids("rename")[0]
        original = self.people[actor - 1]["name"]
        for tick in range(1, 3):
            d = {p["id"]: choice("rest") for p in self.people}
            if tick == 1:
                d[actor] = choice("rename", "Cedar Ash")
            audit = {}
            effects, events, links = society.resolve(self.w, self.people, d, audit)
            calls = {pid: (None, decision) for pid, decision in d.items()}
            archive.save(db, self.w, self.people, calls, effects, events, links, audit)
        self.assertEqual(archive.latest(db)["names"]["records"], [])
        records = observer.query(db, "/api/names", {"key": [f"person:{actor}"]})
        only, = records["rows"]
        self.assertEqual((only["old"], only["new"]), (original, "Cedar Ash"))
        self.assertEqual(only["tick"], 1)
        self.assertEqual(only["reason"], "This honors my neighbors.")
        self.assertEqual(archive.residents(db, 0)[actor - 1]["name"], original)
        self.assertEqual(archive.residents(db, 2)[actor - 1]["name"], "Cedar Ash")


if __name__ == "__main__":
    unittest.main()
