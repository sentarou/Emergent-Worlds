"""Offline, deterministic tests of the settlement rules and resident options."""
from collections import Counter
from copy import deepcopy
import json
import random
import unittest

import frontier
import naming
import progress
import society


def decisions(people, action="rest"):
    return {p["id"]: {"action": action} for p in people}


class FrontierTests(unittest.TestCase):
    def setUp(self):
        w, people = society.genesis()
        progress.begin(w, people, [])
        frontier.begin(w, people)
        naming.begin(w, people)
        self.w, self.people = w, people

    def check_bounds(self):
        w = self.w
        populations = Counter(p["town"] for p in self.people)
        self.assertEqual(sum(populations.values()), 100)
        for name, site in w["lands"].items():
            self.assertLessEqual(populations[name], site["capacity"])
            self.assertTrue(0 <= site["level"] <= frontier.MAX_LEVEL)
            self.assertLessEqual(site["jobs"], site["level"])
            self.assertTrue(0 <= site["survey"] <= site["goal"])
            if site["founded"] is not None:
                self.assertEqual(site["survey"], site["goal"])
                self.assertGreaterEqual(site["level"], 1)
        self.assertTrue(0 <= w["food"] <= w["pantry_capacity"])
        self.assertTrue(all(0 <= w[k] <= 1000 for k in ("wood", "stone")))
        self.assertTrue(all(0 <= w["civ"][k] <= 500 for k in ("metal", "power", "parts")))
        self.assertTrue(0 <= w["civ"]["pads"] <= 16)
        self.assertTrue(all(0 <= p["energy"] <= 100 for p in self.people))
        for p in self.people:
            if p["tool"]:
                self.assertGreater(p["tool"]["durability"], 0)

    def test_no_free_progress_and_no_in_place_migration(self):
        w, people = self.w, self.people
        initial = deepcopy(w["lands"])
        for _ in range(10):
            society.resolve(w, people, decisions(people))
        self.assertEqual(initial, w["lands"])
        self.assertTrue(all(p["town"] == "Alderfall" and not p["tool"] for p in people))
        self.check_bounds()
        for p in people:
            opts = frontier.options(w, people, p)
            self.assertFalse({"found", "migrate", "survey"} & opts.keys())
        d = decisions(people, "craft")
        d[100]["action"] = "found"
        before = deepcopy((w, people))
        with self.assertRaises(ValueError):
            society.resolve(w, people, d)
        self.assertEqual((w, people), before)

    def test_existing_state_can_enable_expansion_without_altering_prior_actions(self):
        w, people = society.genesis()
        progress.begin(w, people, [])
        old, prior = deepcopy((w, people))
        a, b = {}, {}
        society.resolve(w, people, decisions(people), a, expansion=True)
        society.resolve(old, prior, decisions(prior), b)
        self.assertEqual(a, b)
        self.assertNotIn("lands", old)
        frontier.begin(old, prior)
        self.assertEqual((w, people), (old, prior))

    def test_tools_spend_once_then_wear_only_on_success(self):
        w, people = self.w, self.people
        w.update(wood=1, stone=1)
        audit = {}
        society.resolve(w, people, decisions(people, "craft"), audit)
        owners = [p for p in people if p["tool"]]
        self.assertEqual(len(owners), 1)
        p = owners[0]
        self.assertEqual(p["tool"]["name"], "Stone kit")
        self.assertIn(p["name"] + " · tool", audit[p["id"]]["changes"])
        self.assertEqual((w["wood"], w["stone"]), (0, 0))
        self.assertNotIn("craft", frontier.options(w, people, p))
        self.assertIn("survey", frontier.options(w, people, p))
        uses = p["tool"]["durability"]
        w["stocks"]["Quarry"] = 0
        society._labor(w, p, "mine", None, [])
        self.assertEqual(p["tool"]["durability"], uses)
        w["stocks"]["Quarry"] = 200
        p["energy"] = 100
        gain = 4 + int(p["role"] == "Miner") * 2
        for _ in range(uses):
            before = w["stone"]
            society._labor(w, p, "mine", None, [])
            self.assertEqual(w["stone"] - before, gain + 1)
        self.assertIsNone(p["tool"])
        self.assertEqual(frontier.tool_bonus(p, "mine"), 0)
        self.check_bounds()

    def test_survey_found_migration_capacity_and_return(self):
        w, people = self.w, self.people
        d = decisions(people)
        for i in range(1, 21):
            d[i]["action"] = "craft"
        society.resolve(w, people, d)
        d = decisions(people)
        for p in people:
            choice = frontier.options(w, people, p).get("survey")
            if choice and choice[1] == "Sunreach":
                d[p["id"]]["action"] = "survey"
        society.resolve(w, people, d)
        site = w["lands"]["Sunreach"]
        self.assertEqual(site["survey"], site["goal"])
        self.assertIsNone(site["founded"])
        supplies = (w["wood"], w["stone"])
        audit = {}
        society.resolve(w, people, decisions(people, "found"), audit)
        self.assertEqual(site["founded"], w["tick"])
        self.assertEqual(site["capacity"], 8)
        self.assertEqual([p["id"] for p in people if p["town"] == "Sunreach"], [site["founder"]])
        self.assertEqual((w["wood"], w["stone"]), (supplies[0] - 12, supplies[1] - 8))
        self.assertIn("Sunreach · founder", audit[site["founder"]]["changes"])
        d = decisions(people)
        for p in people:
            if p["town"] == "Alderfall":
                d[p["id"]]["action"] = "migrate"
        society.resolve(w, people, d)
        self.check_bounds()
        self.assertEqual(sum(p["town"] == "Sunreach" for p in people), 8)
        d = decisions(people)
        for p in people:
            if p["town"] == "Sunreach":
                d[p["id"]]["action"] = "migrate"
            else:
                self.assertNotIn("migrate", frontier.options(w, people, p))
        society.resolve(w, people, d)
        self.assertTrue(all(p["town"] == "Alderfall" for p in people))
        self.assertIsNotNone(site["founded"])

    def test_local_construction_and_production_are_limited(self):
        w, people = self.w, self.people
        town = w["lands"]["Alderfall"]
        w.update(wood=1000, stone=1000)
        house = town["capacity"]
        bonus = frontier.rest_bonus(w, people[0])
        society.resolve(w, people, decisions(people, "develop"))
        self.assertEqual(town["level"], frontier.MAX_LEVEL)
        self.assertEqual(town["capacity"], house + 8 * (frontier.MAX_LEVEL - 1))
        self.assertEqual(frontier.rest_bonus(w, people[0]) - bonus, 2 * (frontier.MAX_LEVEL - 1))
        self.assertNotIn("develop", frontier.options(w, people, people[0]))
        for _ in range(2):
            audit = {}
            society.resolve(w, people, decisions(people, "tend"), audit)
            self.assertEqual(sum("food" in a["changes"] for a in audit.values()), town["level"])
            self.assertEqual(town["jobs"], town["level"])
            self.check_bounds()

    def test_development_spends_tool_charge_only_on_success(self):
        w, people = self.w, self.people
        p = people[0]
        d = decisions(people)
        d[p["id"]]["action"] = "craft"
        society.resolve(w, people, d)
        self.assertIn("1 carga de herramienta", frontier.options(w, people, p)["develop"][0])
        expected = 2 + int(p["role"] in {"Mason", "Carpenter"})
        uses = p["tool"]["durability"]
        d[p["id"]]["action"] = "develop"
        society.resolve(w, people, d)
        self.assertEqual(w["lands"]["Alderfall"]["work"], expected)
        self.assertEqual(p["tool"]["durability"], uses - 1)
        w["wood"] = 0
        frontier.act(w, people, p, "develop", "Alderfall", [])
        self.assertEqual(p["tool"]["durability"], uses - 1)

    def test_space_requires_guidance_flight_and_shared_ship(self):
        w, people = self.w, self.people
        c = w["civ"]
        c.update(era=6, power=100, metal=10, parts=12, pads=16,
                 known={k: {} for k in ("habitat", "satellite", "rocket")})
        def orbit_crews():
            return [p for p in people if frontier.options(w, people, p).get("survey", ("", ""))[1] == "Orbit"]
        self.assertFalse(orbit_crews())
        c["flights"] = 1
        self.assertTrue(orbit_crews())
        site = w["lands"]["Orbit"]
        for _ in range(3):
            d = decisions(people)
            for p in orbit_crews():
                d[p["id"]]["action"] = "survey"
            society.resolve(w, people, d)
            if site["survey"] == site["goal"]:
                break
        self.assertEqual(site["survey"], site["goal"])
        c["pads"] = 15
        self.assertNotIn("found", frontier.options(w, people, people[0]))
        c["pads"] = 16
        audit = {}
        society.resolve(w, people, decisions(people, "found"), audit)
        self.assertEqual(c["pads"], 0)
        self.assertEqual([pid for pid, a in audit.items() if "pads" in a["changes"]], [site["founder"]])
        self.assertEqual((c["parts"], c["metal"]), (8, 6))
        self.assertEqual(site["capacity"], 4)
        d = decisions(people, "migrate")
        d[site["founder"]]["action"] = "rest"
        society.resolve(w, people, d)
        self.assertEqual(sum(p["town"] == "Orbit" for p in people), 4)
        self.assertEqual(c["parts"], 5)
        self.check_bounds()
        w["lands"]["Sunreach"]["survey"] = w["lands"]["Sunreach"]["goal"]
        c["known"]["bronze"] = {}
        for p in people:
            if p["town"] == "Orbit":
                opts = frontier.options(w, people, p)
                self.assertNotIn("survey", opts)
                self.assertNotIn("found", opts)
                self.assertEqual(opts["migrate"][1], "Alderfall")

    def test_replay_mixed_turns_and_capacity(self):
        w, people = self.w, self.people
        rng = random.Random(42)
        for _ in range(24):
            d = {p["id"]: {"action": rng.choice(sorted(
                society.options(w, people, p).keys() - naming.ACTIONS))} for p in people}
            old, prior = json.loads(json.dumps([w, people]))
            a, b = {}, {}
            actual = society.resolve(w, people, d, a)
            replay = society.resolve(old, prior, dict(reversed(list(d.items()))), b)
            self.assertEqual((old, prior, b, replay), (w, people, a, actual))
            self.check_bounds()


if __name__ == "__main__":
    unittest.main()
