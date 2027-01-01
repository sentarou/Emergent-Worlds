"""Offline settlement rule tests. These never open the live archive or call a model."""
from collections import Counter
import json
import random
import unittest

import society as s


def total_coins(world, people):
    return world["treasury"] + sum(p["coins"] for p in people)


class SocietyTests(unittest.TestCase):
    def setUp(self):
        self.world, self.people = s.genesis()
        self.turn = {p["id"]: {"action": "rest"} for p in self.people}

    def settle(self):
        return s.resolve(self.world, self.people, self.turn)

    def choices(self, p):
        return s.options(self.world, self.people, p)

    def test_distinct_personal_state(self):
        self.assertEqual((self.world, self.people), s.genesis())
        self.assertEqual({p["id"] for p in self.people}, set(range(1, 101)))
        self.assertEqual(len({p["name"].split()[0] for p in self.people}), 100)
        self.assertEqual(len({id(p["relationships"]) for p in self.people}), 100)
        for p in self.people:
            self.assertNotIn(str(p["id"]), p["relationships"])
            self.assertIn(p["place"], s.PLACES)
            self.assertTrue(p["belief"] and p["motivation"])
            self.assertLess(len(s.context(self.world, self.people, p)), 800)
            self.assertGreaterEqual(len(self.choices(p)), 5)

    def test_invalid_preflight_does_not_commit_partial_turn(self):
        self.turn[99]["action"] = "teleport"
        with self.assertRaises(ValueError):
            self.settle()
        del self.turn[99]
        with self.assertRaises(ValueError):
            self.settle()
        self.assertEqual((self.world, self.people), s.genesis())

    def test_json_checkpoint_and_decision_order_independence(self):
        for p in self.people:
            self.turn[p["id"]]["action"] = next(iter(self.choices(p)))
        w, people, turn = json.loads(json.dumps([self.world, self.people, self.turn], sort_keys=True))
        people.reverse()
        shuffled = {int(k): v for k, v in reversed(list(turn.items()))}
        expected = self.settle()
        actual = s.resolve(w, people, shuffled)
        self.assertEqual(expected, actual)
        self.assertEqual(self.world, w)
        self.assertEqual(self.people, people[::-1])

    def test_speech_bonds_and_personal_revisions(self):
        speaker = self.people[0]
        self.turn[speaker["id"]] = dict(action="talk", speech="Meet at dawn.",
                                       belief="We should organize.", motivation="Win a council seat.")
        before = {p["id"]: p["relationships"].copy() for p in self.people}
        effects, _, links = self.settle()
        self.assertEqual(len(links), 1)
        link = links[0]
        self.assertEqual(link["actor"], speaker["id"])
        recipient = self.people[link["target"] - 1]
        for person, other in [(speaker, recipient), (recipient, speaker)]:
            self.assertIn(link["detail"], effects[person["id"]])
            self.assertIn("Meet at dawn.", effects[person["id"]])
            self.assertGreater(person["relationships"][str(other["id"])],
                               before[person["id"]].get(str(other["id"]), 0))
        self.assertEqual(speaker["belief"], "We should organize.")
        self.assertEqual(speaker["motivation"], "Win a council seat.")
        self.assertEqual(sum("Meet at dawn." in msg for msg in effects.values()), 2)
        self.turn[1] = dict(action="rest", belief="", motivation="")
        self.settle()
        self.assertEqual(speaker["belief"], "We should organize.")
        self.assertEqual(speaker["motivation"], "Win a council seat.")

    def test_simultaneous_buyers_cannot_double_spend_food(self):
        seller = self.people[0]
        peers = [p for p in self.people if p["place"] == seller["place"] and p != seller]
        for p in peers:
            p["food"] = 1
            self.turn[p["id"]] = dict(action="trade")
        seller["food"] = 3
        original = seller["coins"]
        coins = total_coins(self.world, self.people)
        effects, _, links = self.settle()
        self.assertEqual(len(links), len(peers))
        self.assertEqual(seller["coins"], original + 1)
        self.assertEqual(seller["food"], 0)
        self.assertEqual(effects[seller["id"]].count("compró"), 1)
        self.assertEqual(total_coins(self.world, self.people), coins)

    def test_scarce_construction_supplies_and_project_unlocks(self):
        self.world.update(wood=2, stone=2)
        for pr in self.world["projects"].values():
            pr["progress"] = pr["goal"] - 1
        for p in self.people:
            self.turn[p["id"]] = dict(action="build")
        effects, events, _ = self.settle()
        self.assertEqual((self.world["wood"], self.world["stone"]), (0, 0))
        self.assertEqual(sum(pr["level"] for pr in self.world["projects"].values()), 1)
        self.assertEqual(sum("terminó" in e for e in events), 1)
        self.assertEqual(sum("No se pudo construir" in e for e in effects.values()), 99)
        self.assertNotIn("build", self.choices(self.people[0]))

    def test_ballots_are_once_per_day_and_reset_after_election(self):
        voter = next(p for p in self.people if "Reservas privadas" in self.choices(p)["vote"])
        self.turn[voter["id"]] = dict(action="vote")
        self.settle()
        self.assertEqual(self.world["votes"]["Private stores"], 1)
        self.assertNotIn("vote", self.choices(voter))
        self.turn[voter["id"]] = dict(action="rest")
        for _ in range(3):
            self.settle()
        self.assertEqual(self.world["day"], 2)
        self.assertEqual(self.world["policy"], "Private stores")
        self.assertEqual(self.world["ballots"], {})
        self.assertEqual(sum(self.world["votes"].values()), 0)
        self.assertIn("vote", self.choices(voter))

    def test_famine_and_overnight_recovery(self):
        self.world.update(tick=3, phase="Night", food=0)
        for p in self.people:
            p.update(food=0, energy=4)
        for pid in self.turn:
            self.turn[pid] = dict(action="talk")
        effects, events, _ = self.settle()
        self.assertTrue(any("100 residentes se quedaron sin comida" in event for event in events))
        for p in self.people:
            self.assertEqual((p["food"], p["energy"]), (0, 12))
            self.assertIn("Perdió 4 de energía", effects[p["id"]])
            self.assertIn("Recuperó 12 de energía durante la noche", effects[p["id"]])

    def test_full_year_invariants(self):
        rng = random.Random(4)
        w, people = self.world, self.people
        coins = total_coins(w, people)
        actions = Counter()
        seasons = set()
        for t in range(112):
            for p in people:
                choice = rng.choice(list(self.choices(p)))
                self.turn[p["id"]] = dict(action=choice)
                actions[choice] += 1
            effects, _, _ = self.settle()
            self.assertEqual(len(effects), 100)
            self.assertEqual(w["tick"], t + 1)
            self.assertEqual(len(people), 100)
            self.assertEqual(total_coins(w, people), coins)
            self.assertTrue(0 <= w["food"] <= w["pantry_capacity"])
            self.assertGreaterEqual(min(w["wood"], w["stone"], w["treasury"]), 0)
            self.assertEqual(sum(w["votes"].values()), len(w["ballots"]))
            for place, stock in w["stocks"].items():
                self.assertTrue(0 <= stock <= s.CAP[place])
            for project in w["projects"].values():
                self.assertTrue(0 <= project["progress"] < project["goal"])
            for p in people:
                self.assertTrue(0 <= p["energy"] <= 100)
                self.assertTrue(0 <= p["food"] <= 7)
                self.assertGreaterEqual(p["coins"], 0)
                self.assertTrue(all(-100 <= val <= 100 for val in p["relationships"].values()))
            seasons.add(w["season"])
        self.assertEqual(seasons, set(s.SEASONS))
        self.assertEqual(w["day"], 29)
        self.assertTrue(all(pr["level"] for pr in w["projects"].values()))
        self.assertTrue(set(s.GATHER) | {"talk", "trade", "steal", "share", "vote", "build"} <= actions.keys())


if __name__ == "__main__":
    unittest.main()
