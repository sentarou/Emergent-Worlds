"""Offline checks for the biology, agency and population rules of the simulation."""
import copy
import unittest

import frontier
import naming
import progress
import simulate
import society
import survival


class SurvivalTests(unittest.TestCase):
    def setUp(self):
        w, people = society.genesis()
        self.world, self.people = w, people[:3]
        progress.begin(w, self.people, [])
        frontier.begin(w, self.people)
        naming.begin(w, self.people)
        survival.begin(w, self.people, [])
        for p in self.people:
            p.update(food=0, energy=0, age=30, place="Commons", relationships={})
        w["food"] = 0

    def settle(self, action="rest", changes=None):
        choices = {p["id"]: {"action": (changes or {}).get(p["id"], action), "reason": "test"}
                   for p in self.people}
        self.audit = {}
        return society.resolve(self.world, self.people, choices, self.audit)

    def options(self, p):
        return society.options(self.world, self.people, p)

    def test_no_retroactive_harm_then_starvation_even_at_zero_energy(self):
        for p in self.people:
            self.assertIn("talk", self.options(p))
        for turn in range(1, 16):
            effects, events, _ = self.settle("talk")
            p = self.people[0]
            self.assertEqual(p["hunger"], turn)
            if turn in (1, 3, 6, 9, 15):
                self.assertEqual(p["condition"], {1:"Hungry", 3:"Malnourished",
                                 6:"Ill", 9:"Critical", 15:"Deceased"}[turn])
            if turn == 14:
                text = simulate.prepare(self.world, self.people, p, [], 0)["messages"][-1]["content"]
                self.assertIn("salud 0, nutrición 0 (Fallecido)", text)
                self.assertIn("muerte permanente", text)
                self.assertIn("forage:", text)
        self.assertIn("murió de inanición", effects[1])
        self.assertEqual(self.world["life"]["deaths"], 3)
        self.assertEqual(self.world["life"]["memorial"], {"1":15,"2":15,"3":15})
        self.assertIn("último residente", events[-1])

    def test_food_allows_recovery_but_does_not_instantly_cure_illness(self):
        for _ in range(7):
            self.settle("talk")
        p = self.people[0]
        old = p["health"]
        self.world["food"] = 200
        self.settle()
        self.assertEqual((p["nutrition"], p["health"], p["hunger"], p["last_meal"]), (24,old,0,"pantry"))
        for _ in range(11):
            self.settle()
        self.assertEqual((p["health"], p["nutrition"], p["condition"]), (100,100,"Healthy"))

    def test_zero_energy_foraging_uses_one_real_ration_and_can_fail(self):
        self.world["stocks"].update(Orchards=1, Harbor=0)
        for p in self.people:
            self.assertIn("forage", self.options(p))
            self.assertFalse({"harvest","fish"} & self.options(p).keys())
        effects, _, _ = self.settle("forage")
        self.assertEqual(self.world["life"]["gathered"], 1)
        self.assertEqual(self.world["life"]["missed"], 2)
        self.assertEqual(sum("No se pudo recoger" in s for s in effects.values()), 2)
        winner = min(self.audit, key=lambda pid:self.audit[pid]["rank"])
        self.assertEqual(self.audit[winner]["changes"]["Orchards stocks"], [1,0])
        self.world["stocks"].update(Orchards=0, Harbor=0)
        self.assertNotIn("forage", self.options(self.people[0]))
        self.world["stocks"]["Harbor"] = 5
        self.people[0]["town"] = "Orbit"
        self.assertNotIn("forage", self.options(self.people[0]))

    def test_illness_reduces_yield_and_rest(self):
        for p in self.people:
            p.update(energy=40, role="Grower")
        healthy, sick, resting = self.people
        self.world["stocks"]["Harbor"] = 0
        baseline = society._rest(self.world, healthy)
        for p in (sick, resting):
            p.update(health=50,condition="Ill",nutrition=20)
        self.assertIn("8 de comida", self.options(healthy)["harvest"])
        self.assertIn("6 de comida", self.options(sick)["harvest"])
        e, _, _ = self.settle(changes={1:"harvest",2:"harvest"})
        self.assertIn("Recogió 8", e[1])
        self.assertIn("Recogió 6", e[2])
        self.assertEqual(resting["energy"], 40 + baseline - 16)

    def test_voluntary_parenthood_and_bed_race(self):
        w = self.world
        w["food"] = 100
        w["lands"]["Alderfall"]["capacity"] = len(self.people)
        for p in self.people:
            p.update(energy=80)
            self.assertNotIn("raise", self.options(p))
        w["lands"]["Alderfall"]["capacity"] += 1
        for p in self.people:
            self.assertIn("raise", self.options(p))
        self.settle()
        self.assertEqual(len(self.people), 3)
        prior = copy.deepcopy((w, self.people))
        self.settle("raise")
        self.assertEqual(len(self.people), 4)
        self.assertEqual(w["life"]["births"], 1)
        child = self.people[-1]
        parent = next(p for p in self.people if p["id"] == child["parent"])
        self.assertEqual(parent["children"], [child["id"]])
        self.assertEqual(child["generation"], 2)
        self.assertEqual(child["food"], 2)
        self.assertEqual(w["food"], 92)
        self.assertEqual(set(self.options(child)), {"call", "rest"})
        self.assertNotIn("raise", self.options(parent))
        w2, other = prior
        other.reverse()
        society.resolve(w2, other, {p["id"]:dict(action="raise",reason="test") for p in other})
        self.assertEqual(w, w2)
        self.assertEqual(sorted(other,key=lambda p:p["id"]), self.people)

    def test_inheritance_aging_and_succession(self):
        w, parent = self.world, self.people[0]
        w["food"] = 100
        parent.update(energy=80)
        self.settle(changes={1:"raise"})
        child = self.people[-1]
        _, _, links = self.settle(changes={child["id"]:"call"})
        self.assertTrue(any(l["target"] == 1 for l in links))
        coins = parent["coins"]
        parent["age"] = parent["lifespan"] - 1
        parent["birthday"] = 3
        effects, _, _ = self.settle()
        self.assertEqual(parent["cause"], "old age")
        self.assertEqual(child["coins"], coins)
        self.assertIn("heredó", effects[child["id"]])
        self.people = [p for p in self.people if not p["died"]]
        child["age"] = 6
        self.assertIn("learn", self.options(child))
        self.assertNotIn("mine", self.options(child))
        self.settle(changes={child["id"]:"learn"})
        self.assertEqual(sum(child["expertise"]), 1)
        child.update(age=17, birthday=5)
        trade = child["vocation"]
        self.settle()
        self.assertEqual((child["age"], child["role"]), (18, trade))
        self.assertTrue({"fish", "harvest"} & self.options(child).keys())

    def test_no_automatic_birth_no_retroactive_damage(self):
        w, people = society.genesis()
        w["food"] = 0
        for p in people:
            p.update(food=0, energy=0)
        society.resolve(w, people, {p["id"]:dict(action="rest") for p in people},
                        enable=True, expansion=True, registry=True, survival=True)
        self.assertEqual(w["life"]["missed"], 100)
        w["food"] = 500
        for p in people:
            self.assertEqual((p["health"],p["nutrition"],p["hunger"]), (100,100,0))
            self.assertNotIn("raise", society.options(w, people, p))


if __name__ == "__main__":
    unittest.main()
