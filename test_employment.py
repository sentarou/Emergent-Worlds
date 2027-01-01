"""Work and meal lotteries use the same pre-turn world and independent orders."""
from copy import deepcopy
import json
import random
import unittest

import frontier
import progress
import society
import survival


class EmploymentTests(unittest.TestCase):
    def setUp(self):
        self.w, people = society.genesis()
        self.people = people[:8]
        progress.begin(self.w, self.people, [])
        frontier.begin(self.w, self.people)
        survival.begin(self.w, self.people, [])
        for p in self.people:
            p.update(energy=50, food=1, role="Grower", age=30)
        self.decisions = {p["id"]: {"action": "tend"} for p in self.people}

    def resolve(self, **kwargs):
        audit = {}
        society.resolve(self.w, self.people, self.decisions, audit, **kwargs)
        return audit

    def test_opt_in_is_immediate_and_persists_without_defaulting_to_rest(self):
        old, residents = deepcopy((self.w, self.people))
        legacy = {}
        society.resolve(old, residents, self.decisions, legacy)
        self.assertNotIn("employment", old)
        self.assertNotIn("meal_rank", legacy[1])
        audit = self.resolve(employment=True)
        self.assertEqual(self.w["employment"]["Alderfall"], {
            "applications": 8, "capacity": 1, "filled": 1, "jobs": 7, "storage": 0, "supplies": 0})
        for p in self.people:
            record = audit[p["id"]]
            self.assertEqual(record["blocked"], "" if record["rank"] == 1 else "jobs")
            self.assertEqual(record["fallback"], "")
            self.assertFalse(record["fallback_used"])
            self.assertEqual(p["energy"], 35 if record["rank"] == 1 else 50)

        for decision in self.decisions.values():
            decision["fallback"] = "rest"
        audit = self.resolve()
        self.assertEqual(self.w["employment"]["Alderfall"]["applications"], 8)
        self.assertEqual(sum(r["fallback_used"] for r in audit.values()), 7)
        self.assertEqual(sum(p["energy"] for p in self.people), 8 * 50 - 2 * 15 + 7 * 44)

    def test_rejections_by_town_with_competing_limits(self):
        for capacity, parts, reason in [(1, 499, "jobs"), (2, 499, "storage"), (2, 0, "supplies")]:
            with self.subTest(reason=reason):
                w, people = deepcopy((self.w, self.people))
                w["lands"]["Orbit"].update(founded=0, level=capacity, capacity=4)
                w["civ"].update(metal=1, power=50, parts=parts)
                for p in people[:4]:
                    p.update(town="Orbit", place="Commons")
                audit = {}
                society.resolve(w, people, self.decisions, audit, employment=True)
                self.assertEqual(set(w["employment"]), {"Alderfall", "Orbit"})
                self.assertEqual(w["employment"]["Alderfall"]["jobs"], 3)
                orbit = w["employment"]["Orbit"]
                self.assertEqual((orbit["applications"], orbit["filled"], orbit[reason]), (4, 1, 3))
                self.assertEqual(sum(orbit[k] for k in ("jobs", "storage", "supplies")), 3)
                self.assertCountEqual([audit[p["id"]]["blocked"] for p in people[:4]], [""] + [reason] * 3)
                self.assertEqual((w["civ"]["metal"], w["civ"]["power"]), (0, 49))
                self.assertEqual(w["civ"]["parts"], min(500, parts + 6))

    def test_foraging_keeps_original_binding_after_source_runs_out(self):
        self.w["stocks"].update(Orchards=3, Harbor=2)
        self.w["food"] = 0
        for p in self.people:
            p["food"] = 0
            self.decisions[p["id"]]["fallback"] = "forage"
        audit = self.resolve(employment=True)
        rejected = [r for r in audit.values() if r["blocked"]]
        self.assertEqual(len(rejected), 7)
        self.assertTrue(all(r["fallback_used"] and r["fallback_target"] == "Orchards" for r in rejected))
        self.assertEqual(self.w["life"]["gathered"], 3)
        self.assertEqual(self.w["food"], 6 + 3 - 8)
        self.assertEqual(sum(p["energy"] for p in self.people), 8 * 50 - 15)

    def test_failed_alternative_identifies_depletion_and_not_full_storage(self):
        self.w["stocks"].update(Orchards=1, Harbor=0)
        for d in self.decisions.values():
            d["fallback"] = "harvest"
        audit = {}
        effects, _, _ = society.resolve(self.w, self.people, self.decisions, audit, employment=True)
        last = next(pid for pid, entry in audit.items() if entry["rank"] == 8)
        self.assertEqual(audit[last]["blocked"], "jobs")
        self.assertIn("Fuente agotada", effects[last])
        self.assertNotIn("Almacén lleno", effects[last])

    def test_one_fallback_claims_last_supplies_without_double_charging(self):
        self.w.update(wood=2, stone=2)
        for d in self.decisions.values():
            d["fallback"] = "develop"
        audit = self.resolve(employment=True)
        self.assertEqual(sum(r["fallback_used"] for r in audit.values()), 7)
        self.assertEqual((self.w["wood"], self.w["stone"]), (0, 0))
        self.assertEqual(self.w["lands"]["Alderfall"]["work"], 1)
        self.assertCountEqual([p["energy"] for p in self.people], [35, 35] + [50] * 6)

    def test_winners_skip_their_alternative_and_other_workers_keep_their_targets(self):
        for action in ("vote", "build", "harvest"):
            with self.subTest(action=action):
                w, people = deepcopy((self.w, self.people))
                w["stocks"]["Harbor"] = 0
                targets = {p["id"]: society._choices(w, people, p)[action][1] for p in people}
                choices = {pid: {"action": "tend", "fallback": action} for pid in targets}
                audit = {}
                society.resolve(w, people, choices, audit, employment=True)
                for p in people:
                    pid = p["id"]
                    record = audit[pid]
                    self.assertEqual(record["fallback_used"], record["rank"] != 1)
                    if record["fallback_used"]:
                        self.assertEqual(record["fallback_target"], targets[pid])
                        self.assertEqual(p["energy"], 50 if action == "vote" else 35)
                if action == "vote":
                    self.assertEqual(w["ballots"], {str(i): t for i, t in targets.items() if audit[i]["blocked"]})
                elif action == "build":
                    self.assertEqual(sum(v["progress"] for v in w["projects"].values()), 7)
                else:
                    self.assertEqual(sum(p["food"] > 0 for p in people), 7)

    def test_invalid_requests_cannot_partially_settle(self):
        prior = deepcopy((self.w, self.people))
        for invalid in ("tend", "launch", "forage", "invented"):
            self.decisions[8]["fallback"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.resolve(employment=True)
            self.assertEqual((self.w, self.people), prior)

    def test_independent_meal_order_is_effective_and_replayable(self):
        self.w["food"] = 3
        for p in self.people:
            p["food"] = 0
            self.decisions[p["id"]] = {"action": "rest", "fallback": "vote"}
        old, residents = json.loads(json.dumps([self.w, self.people]))
        audit, replay = {}, {}
        result = society.resolve(self.w, self.people, self.decisions, audit, employment=True)
        repeated = society.resolve(old, residents, dict(reversed(self.decisions.items())), replay, employment=True)
        self.assertEqual((old, residents, replay, repeated), (self.w, self.people, audit, result))
        self.assertFalse(self.w["ballots"])
        self.assertNotEqual(audit[1]["seed"], audit[1]["meal_seed"])
        for rank, seed in (("rank", "seed"), ("meal_rank", "meal_seed")):
            order = sorted(audit)
            random.Random(audit[1][seed]).shuffle(order)
            self.assertEqual([audit[pid][rank] for pid in order], list(range(1, 9)))
        for p in self.people:
            self.assertEqual(p["last_meal"] == "pantry", audit[p["id"]]["meal_rank"] <= 3)


if __name__ == "__main__":
    unittest.main()
