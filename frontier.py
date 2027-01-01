"""Optional exploration, migration, tools and local production.

All targets are bound at the start of a shift. The general settlement lottery
also settles races for land, housing, construction supplies and production
slots. No research, migration or production happens simply by waiting.
"""
from collections import Counter

import i18n
import progress

ACTIONS = {"craft", "survey", "found", "develop", "migrate", "tend"}
LANDS = {
    "Alderfall": ("River", "food", 6, 0),
    "Sunreach": ("Plains", "food", 9, 8),
    "Pinewatch": ("Forest", "wood", 8, 10),
    "Stonecross": ("Mountains", "stone", 8, 12),
    "Cinder Bay": ("Volcano", "metal", 4, 16),
    "Frostmere": ("Snow", "food", 8, 14),
    "Highwater": ("Coast", "food", 9, 10),
    "Orbit": ("Orbit", "parts", 6, 20),
}
TOOLS = {
    "Stone kit": (1, 5, {"wood": 1, "stone": 1}),
    "Bronze kit": (2, 8, {"wood": 2, "stone": 2}),
    "Steel kit": (2, 12, {"wood": 1, "metal": 2}),
    "Power kit": (3, 15, {"parts": 2, "metal": 1, "power": 3}),
}
MAX_LEVEL = 6
LABOR = {"harvest", "fish", "log", "mine", "build", "develop"}
LAND_COST = {"wood": 12, "stone": 8}
ORBIT_COST = {"pads": 16, "power": 8, "parts": 4, "metal": 4}
PASSAGE = {"power": 2, "parts": 1}


def begin(w, people):
    if "lands" in w:
        return
    w["lands"] = {}
    for key, (biome, resource, output, goal) in LANDS.items():
        home = key == "Alderfall"
        w["lands"][key] = dict(
            biome=biome, resource=resource, output=output,
            founded=0 if home else None, founder=None,
            level=int(home), capacity=100 if home else 0,
            survey=0, goal=goal, work=0, required=8,
            last_tended=None, jobs=0,
        )
    for p in people:
        p.update(town="Alderfall", tool=None)


def tool_bonus(p, action):
    return p["tool"]["bonus"] if p.get("tool") and action in LABOR else 0


def wear(p, action):
    if not p.get("tool") or action not in LABOR | {"survey"}:
        return ""
    tool = p["tool"]
    tool["durability"] -= 1
    if not tool["durability"]:
        p["tool"] = None
        return f" {i18n.label(tool['name'])} se desgastó."
    return f" A {i18n.label(tool['name'])} le quedan {tool['durability']} usos."


def rest_bonus(w, p):
    return 2 * w["lands"][p["town"]]["level"] if "lands" in w else 0


def context(w, p):
    town, tool = p["town"], p["tool"]
    site = w["lands"][town]
    place = i18n.place_label(w, town)
    inventory = f"{i18n.label(tool['name'])} ({tool['durability']} usos)" if tool else "sin herramientas"
    return (f"Hogar: {place}, nivel {site['level']} ({i18n.label(site['biome'])}, "
            f"recurso local {i18n.label(site['resource'])}). "
            f"Llevas {inventory}. Los pueblos comparten suministros. El trabajo fronterizo y los viajes cuestan 15 de energía.")


def _craft(w):
    c = w.get("civ", {"known": {}, "era": 0})
    tiers = (True, "bronze" in c["known"], c["era"] >= 3, c["era"] >= 5)
    for name, enabled in reversed(list(zip(TOOLS, tiers, strict=True))):
        if enabled and progress.can(w, TOOLS[name][2]):
            return name


def _reachable(w, name):
    c = w.get("civ", {"era": 0})
    if name == "Orbit":
        return c["era"] == 6 and c["flights"] > 0 and {"satellite", "rocket", "habitat"} <= c["known"].keys()
    if name == "Cinder Bay":
        return c["era"] >= 3
    return True


def _price(bill):
    return progress.price(bill)


def _bill(action, target):
    if action == "craft":
        return TOOLS[target][2]
    if action == "found":
        return ORBIT_COST if target == "Orbit" else LAND_COST
    if action == "develop":
        return {"metal": 2, "parts": 1} if target == "Orbit" else {"wood": 2, "stone": 2}
    if action == "migrate" and target == "Orbit":
        return PASSAGE
    if action == "tend" and target == "Orbit":
        return {"metal": 1, "power": 1}
    return {}


def _beds(name):
    return 4 if name == "Orbit" else 8


def _work(p):
    return 1 + int(p["role"] in {"Mason", "Carpenter"}) + tool_bonus(p, "develop")


def _jobs(w, site):
    return site["jobs"] if site["last_tended"] == w["tick"] + 1 else 0


def _yield(w, site):
    resource = site["resource"]
    limit = dict(food=w["pantry_capacity"], wood=1000, stone=1000).get(resource, 500)
    stock = w[resource] if resource in w else w["civ"][resource]
    return max(0, min(site["output"], limit - stock))


def job_counts():
    return dict(applications=0, filled=0, jobs=0, storage=0, supplies=0)


def production_block(w, town):
    """First constraint that prevents this prebound application at its work rank."""
    site = w["lands"][town]
    place = i18n.place_label(w, town)
    jobs = _jobs(w, site)
    if jobs >= site["level"]:
        return "jobs", f"{place}: los {jobs}/{site['level']} empleos están ocupados."
    if not _yield(w, site):
        return "storage", f"{place}: almacén de {i18n.label(site['resource'])} lleno."
    bill = _bill("tend", town)
    if not progress.can(w, bill):
        missing = {k: n - w["civ"][k] for k, n in bill.items() if w["civ"][k] < n}
        return "supplies", f"{place}: faltan {_price(missing)} para producir."
    return "", ""


def employment_report(w):
    """Only the previous settled shift is public while residents choose."""
    lines = []
    for town, s in w.get("employment", {}).items():
        causes = [f"{s[key]} {reason}" for key, reason in (
            ("jobs", "sin empleo"), ("storage", "almacén lleno"), ("supplies", "faltan insumos")
        ) if s[key]]
        line = (f"{i18n.place_label(w, town)} ({i18n.label(w['lands'][town]['resource'])}): "
                f"{s['applications']} solicitudes, {s['filled']}/{s['capacity']} empleos cubiertos")
        lines.append(line + (", rechazadas: " + ", ".join(causes) if causes else "") + ".")
    return " La producción del turno anterior: " + " ".join(lines) if lines else ""


def options(w, people, p):
    """Rotate destinations by resident and tick, independent of storage order."""
    if p["energy"] < 15:
        return {}
    town, lands = p["town"], w["lands"]
    choices = {}
    site = lands[town]
    place = i18n.place_label(w, town)
    if not p["tool"] and (kit := _craft(w)):
        bonus, uses, bill = TOOLS[kit]
        choices["craft"] = (f"Fabricar {i18n.place_label(w, kit)} por {_price(bill)}: +{bonus} recolección o construcción durante {uses} usos", kit)
    bill = _bill("develop", town)
    if site["level"] < MAX_LEVEL and progress.can(w, bill):
        wear_note = " y 1 carga de herramienta" if p["tool"] else ""
        choices["develop"] = (
            f"Construir +{_work(p)} en {place} {site['work']}/{site['required']} por {_price(bill)}{wear_note}. "
            f"El siguiente nivel añade {_beds(town)} camas, 1 empleo, +2 de descanso", town)
    bill = _bill("tend", town)
    gain = _yield(w, site)
    if gain and _jobs(w, site) < site["level"] and progress.can(w, bill):
        cost = f" con {_price(bill)}" if bill else ""
        choices["tend"] = (f"Producir hasta {gain} de {i18n.label(site['resource'])} para el pueblo en {place}{cost} "
                           f"({site['level']} empleo{'s' if site['level'] != 1 else ''} por turno)", town)

    occupancy = Counter(q["town"] for q in people)
    survey, found, migrate = [], [], []
    for key in LANDS:
        dest = lands[key]
        if dest["founded"] is not None:
            if (key != town and occupancy[key] < dest["capacity"]
                    and progress.can(w, _bill("migrate", key))):
                migrate.append(key)
        elif town != "Orbit" and _reachable(w, key):
            if dest["survey"] < dest["goal"]:
                if p["tool"] or {"script", "bronze"} & w.get("civ", {}).get("known", {}).keys() or key == "Orbit":
                    survey.append(key)
            elif progress.can(w, _bill("found", key)):
                found.append(key)

    index = p["id"] + w["tick"]
    if survey:
        key = survey[index % len(survey)]
        dest = lands[key]
        cost = " usando 1 carga de herramienta" if p["tool"] else ""
        choices["survey"] = (f"Cartografiar {i18n.place_label(w, key)} ({i18n.label(dest['biome'])}, "
                             f"{i18n.label(dest['resource'])}) {dest['survey']}/{dest['goal']}{cost}", key)
    if found:
        key = found[index % len(found)]
        choices["found"] = (f"Fundar y mudarse a {i18n.place_label(w, key)} "
                            f"(recurso local {i18n.label(lands[key]['resource'])}) "
                            f"por {_price(_bill('found', key))}", key)
    if migrate:
        key = migrate[index % len(migrate)]
        dest = lands[key]
        cost = f" por {_price(PASSAGE)}" if key == "Orbit" else ""
        choices["migrate"] = (f"Mudarse a {i18n.place_label(w, key)}{cost} "
                              f"({occupancy[key]}/{dest['capacity']} residentes, "
                              f"recurso local {i18n.label(dest['resource'])})", key)
    return choices


def act(w, people, p, action, target, events):
    """Resolve a preflighted intent. Reject lost races before charging any costs."""
    site = w["lands"].get(target)
    bill = _bill(action, target)
    if p["energy"] < 15 or not progress.can(w, bill):
        return "No se pudo completar la acción. Energía o suministros insuficientes. No se gastó nada."
    if action == "craft":
        bonus, uses, _ = TOOLS[target]
        p["tool"] = dict(name=target, durability=uses, bonus=bonus)
        result = f"Fabricó {i18n.label(target)} (+{bonus} recolección o construcción, {uses} usos)."
    elif action == "survey":
        place = i18n.place_label(w, target)
        remaining = site["goal"] - site["survey"]
        if not remaining:
            return f"Otros ya cartografiaron {place}. Conservó herramientas y energía."
        gain = min(remaining, 1 + int(bool(p["tool"])) + int("rail" in w.get("civ", {}).get("known", {})))
        site["survey"] += gain
        result = f"Cartografió {gain} puntos de {place} ({site['survey']}/{site['goal']})." + wear(p, action)
        if gain == remaining:
            events.append(f"{p['name']} terminó de cartografiar {place}. Ya es posible fundar un asentamiento.")
    elif action == "found":
        place = i18n.place_label(w, target)
        if site["founded"] is not None or site["survey"] != site["goal"]:
            return f"No se pudo fundar {place}. No queda ningún sitio abierto ya cartografiado."
        site.update(founded=w["tick"] + 1, founder=p["id"], level=1, capacity=_beds(target))
        p.update(town=target, place="Commons")
        result = f"Fundó {place} y se mudó allí. Espacio para {site['capacity']} residentes."
        events.append(f"{p['name']} fundó {place}, un nuevo asentamiento de tipo {i18n.label(site['biome']).lower()}.")
    elif action == "migrate":
        place = i18n.place_label(w, target)
        if sum(q["town"] == target for q in people) >= site["capacity"]:
            return f"{place} se llenó. Se quedó en {i18n.place_label(w, p['town'])} sin gastar recursos."
        result = f"Se mudó de {i18n.place_label(w, p['town'])} a {place}."
        p.update(town=target, place="Commons")
    elif action == "develop":
        place = i18n.place_label(w, target)
        if site["level"] >= MAX_LEVEL:
            return f"{place} alcanzó su nivel máximo de construcción antes de empezar el trabajo."
        gain = min(site["required"] - site["work"], _work(p))
        site["work"] += gain
        result = f"Aportó {gain} de trabajo de construcción en {place}." + wear(p, action)
        if site["work"] == site["required"]:
            site["level"] += 1
            site["work"] = 0
            site["required"] = site["required"] + 4 if site["level"] < MAX_LEVEL else 0
            site["capacity"] += _beds(target)
            result += f" Alcanzó el nivel {site['level']}, ahora {site['capacity']} camas."
            events.append(f"{p['name']} completó el nivel {site['level']} de {place}, añadiendo {_beds(target)} camas.")
    elif action == "tend":
        place = i18n.place_label(w, target)
        gain, jobs = _yield(w, site), _jobs(w, site)
        if not gain or jobs >= site["level"]:
            return f"{place} no tiene empleos ni espacio de almacenamiento disponibles. No se gastó energía."
        site.update(last_tended=w["tick"] + 1, jobs=jobs + 1)
        item = site["resource"]
        (w if item in w else w["civ"])[item] += gain
        result = f"Produjo {gain} de {i18n.label(item)} para el pueblo en {place}."
    else:
        raise ValueError(f"Acción fronteriza desconocida: {action}")
    progress.pay(w, bill)
    p["energy"] -= 15
    cost = f" y {_price(bill)}" if bill else ""
    return result + f" Gastó 15 de energía{cost}."


def ledger(w, p):
    tool = p["tool"] or {}
    out = {f"{p['name']} · town": p["town"], f"{p['name']} · tool": tool.get("name"),
           f"{p['name']} · durability": tool.get("durability", 0),
           f"{p['name']} · tool bonus": tool.get("bonus", 0)}
    for name, site in w["lands"].items():
        for key in ("founded", "founder", "level", "capacity", "survey", "work", "required"):
            out[f"{name} · {key}"] = site[key]
        out[f"{name} · local jobs filled"] = _jobs(w, site)
    return out
