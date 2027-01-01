"""Deterministic rules of Alderfall. Only resident decisions come from models.

Every actor observes the same start-of-turn snapshot. Their intents and
interlocutors are locked in before a seeded lottery settles competition over
scarce resources. All persistent state fits in the JSON world and people.
"""
import random
import re

import i18n
import progress
import naming
import frontier
import survival as life

PLACES = ["Orchards", "Woodlands", "Quarry", "Market", "Commons", "Harbor"]
PHASES = ("Morning", "Afternoon", "Evening", "Night")
SEASONS = ("Spring", "Summer", "Autumn", "Winter")
POLICIES = {"Equal shares": 3, "Common table": 5, "Private stores": 1}
PROJECTS = {
    "Irrigation": ("Orchards", "Brotes de fruta más rápidos"),
    "Breakwater": ("Harbor", "Vuelven más peces cada turno"),
    "Tree nursery": ("Woodlands", "Rebrote de madera más rápido"),
    "Stoneworks": ("Quarry", "Expone piedra nueva más rápido"),
    "Granary": ("Market", "Mayor almacenamiento común de comida"),
    "Bathhouse": ("Commons", "Descanso más reparador"),
}
ROLES = {
    "Grower": "harvest", "Beekeeper": "harvest",
    "Fisher": "fish", "Sailor": "fish",
    "Forester": "log", "Carpenter": "build",
    "Miner": "mine", "Mason": "build",
    "Merchant": "trade", "Weaver": "trade",
    "Healer": "share", "Teacher": "talk",
}
GATHER = {
    "harvest": ("Orchards", "food", 6),
    "fish": ("Harbor", "food", 6),
    "log": ("Woodlands", "wood", 4),
    "mine": ("Quarry", "stone", 4),
}
FALLBACKS = (set(GATHER) | {"rest", "vote", "build", "forage"}
             | frontier.ACTIONS | progress.ACTIONS) - {"tend"}
CAP = {"Orchards": 420, "Harbor": 390, "Woodlands": 250, "Quarry": 230}
NAMES = """
Ada Eli Mira Finn Iris Leo Nia Theo Cleo Arlo
Luna Omar Nell Silas Mae Hugo June Ravi Tess Bram
Isla Abel Amara Emmett Rosa Ivo Sora Milo Wren Jon
Lila Otto Keira Felix Ivy Noah Yara Ellis Esme Emile
Alma Ben Pia Ezra Lyra Owen Adaire Rhys Talia Orin
Zoe Ian Anya Jonah Hara Soren Lark Kit Hazel Jude
Elena Amos Ines Oscar Dina Kian Lina Luka Esther Enzo
Asha Kai Flora Andre Noemi Axel Juno Sami Fern Jasper
Lena Remy Astrid Theoan Emery Morgan Celia Matteo Gwen Beck
Rhea Reed Alba Sol Nori Micah Elin Miles Mara Robin
""".split()
FAMILIES = """
Alder Vale Imani Rivers Flint Moreno Watanabe Patel Moss Ha
Bauer Noor Silva Osei Lin Ellis Stone Okafor Vega Hart
Novak Cho Reed Wells Quinn Costa Park Amin Sen Brooks
""".split()
TRAITS = ("paciente", "curioso", "ahorrador", "audaz", "inventivo", "ambicioso",
          "escéptico", "protector", "generoso", "orgulloso", "cauteloso", "pragmático")
BELIEFS = (
    "Las comidas compartidas mantienen unido al pueblo",
    "El trabajo debe ganar privilegios",
    "Demasiada caridad genera dependencia",
    "La tradición merece respeto",
    "Conservar supera al beneficio inmediato",
    "Las ideas nuevas merecen una oportunidad",
    "El comercio convierte a extraños en aliados",
    "Una promesa obliga tanto como una ley",
    "El poder debe rotar entre los vecinos",
    "La familia es lo primero",
    "Construir para el futuro vale el sacrificio",
    "Nadie debería pasar hambre",
    "Un buen pueblo hace tiempo para el arte",
    "La justicia importa más que la lealtad",
    "La disidencia protege a la comunidad",
    "La autosuficiencia trae libertad",
)
GOALS = (
    "Ganarse la confianza de {friend}", "Lograr que {project} esté construido antes del invierno",
    "Convencer a {friend} de apoyar la Mesa común", "Ganar lo suficiente para abrir una tienda",
    "Hacerme un nombre como {role}", "Mantener {place} bien abastecido",
    "Dejar un legado en {place}", "Ayudar a {friend} en tiempos difíciles",
    "Proteger nuestras reservas del desperdicio", "Organizar un festín con {friend}",
    "Defender la propiedad privada en la próxima votación", "Asegurar un suministro estable de comida",
    "Demostrar que {project} vale su coste", "Hacer las paces con {rival}",
    "Superar a {rival} en el trabajo", "Aprender otros oficios de {friend}",
)


def genesis():
    rng = random.Random(429)
    world = dict(tick=0, day=1, phase=PHASES[0], season=SEASONS[0], weather="Clear",
                 food=230, wood=46, stone=34, treasury=240, pantry_capacity=600,
                 policy="Equal shares", votes=dict.fromkeys(POLICIES, 0), ballots={},
                 stocks=CAP.copy(), projects={
                     key: dict(progress=0, goal=24, level=0, benefit=benefit, place=site)
                     for key, (site, benefit) in PROJECTS.items()
                 })
    names = NAMES.copy()
    rng.shuffle(names)
    roles = list(ROLES) * 8 + ["Grower", "Fisher", "Forester", "Miner"]
    rng.shuffle(roles)
    people = []
    for i, (name, role) in enumerate(zip(names, roles, strict=True)):
        place = PLACES[i % 6]
        nearby = [j for j in range(len(names)) if j != i and j % 6 == i % 6]
        friend, rival = rng.sample(nearby, 2)
        other = rng.choice([j for j in range(len(names)) if j % 6 != i % 6])
        people.append(dict(
            id=i + 1, name=f"{name} {rng.choice(FAMILIES)}", role=role,
            trait=rng.choice(TRAITS), age=rng.randrange(18, 81), place=place,
            energy=rng.randrange(53, 101), food=rng.randint(1, 5), coins=rng.randint(2, 6),
            belief=rng.choice(BELIEFS),
            motivation=rng.choice(GOALS).format(
                friend=names[friend], rival=names[rival], place=i18n.label(place),
                role=i18n.label(role).lower(), project=i18n.label(rng.choice(list(PROJECTS)))),
            relationships={str(friend + 1): rng.randint(18, 50),
                           str(rival + 1): -rng.randint(9, 29),
                           str(other + 1): rng.randint(5, 20)},
        ))
    return world, people


def _rest(w,p):
    recovery = 42 + min(30, w["projects"]["Bathhouse"]["level"] * 2)
    if "lands" in w:
        recovery += frontier.rest_bonus(w, p)
    return recovery - 8 * life.impairment(p)


def _choices(w, people, p):
    """Return descriptions and bindings, independent of list order and wall time."""
    pid = p["id"]
    rng = random.Random(8913 * w["tick"] + pid)
    skill = ROLES.get(p["role"])
    nearby = sorted((q for q in people if q["place"] == p["place"] and q.get("town")==p.get("town") and q["id"] != pid),
                    key=lambda q: q["id"])
    rng.shuffle(nearby)
    result = {"rest": (f"Recuperar {_rest(w,p)} de energía aquí", None)}
    tech = w.get("civ",{}).get("known",{})
    if p["energy"] >= 15 or ("bronze" in tech and p["energy"] >= 11):
        for pair in [("harvest", "fish"), ("log", "mine")]:
            if p["energy"] < 15 and pair[0]=="harvest":
                continue
            possible = [act for act in pair if w["stocks"][GATHER[act][0]] > 0]
            if not possible:
                continue
            action = skill if skill in possible and rng.random() < .65 else rng.choice(possible)
            place, item, base = GATHER[action]
            bonus = 2 if (action=="log" and "mill" in tech) or (action=="mine" and "rail" in tech) else 0
            if "lands" in w:
                bonus+=frontier.tool_bonus(p,action)
            units = min(w["stocks"][place], base + bonus + int(skill == action) * 2 - life.impairment(p))
            if item == "food":
                tax = min(POLICIES[w["policy"]], units - 1)
                gain = f"{units} de comida ({tax} pública)"
            else:
                gain = f"{units} de {i18n.label(item)} pública + jornal" + (" (11 energía)" if "bronze" in tech else "")
            result[action] = (f"{i18n.place_label(w, place)}: hasta {gain}", None)
        if p["energy"]>=15 and min(w["wood"], w["stone"]) >= 2:
            name = rng.choice(sorted(w["projects"]))
            pr = w["projects"][name]
            result["build"] = (f"{i18n.place_label(w, name)} {pr['progress']}/{pr['goal']} + jornal: {pr['benefit']}", name)
    if str(pid) not in w["ballots"]:
        policy = rng.choice(list(POLICIES))
        result["vote"] = (f"{i18n.place_label(w, policy)}: {POLICIES[policy]}/6 de comida al pueblo", policy)
    if nearby:
        def relation(q):
            return p["relationships"].get(str(q["id"]), 0)
        def identify(q):
            return f"{q['name'].split()[0]} (vínculo {relation(q):+d})"

        known = [q for q in nearby if relation(q)]
        contact = rng.choice(known) if known and rng.random() < .6 else nearby[0]
        result["talk"] = (f"Hablar con {identify(contact)}, {i18n.label(contact['role'])}", contact["id"])
        needy = min(nearby, key=lambda q: q["food"])
        if "life" in w and p["children"]:
            needy = min(nearby, key=lambda q: (q["food"], q["id"] not in p["children"]))
        if p["food"] >= 2 and needy["food"] < p["food"]:
            result["share"] = (f"Dar 1 comida a {identify(needy)}, tiene {needy['food']}", needy["id"])
        supplier = max(nearby, key=lambda q: q["food"])
        if supplier["food"] >= 3 and p["food"] <= 3:
            if p["coins"]:
                result["trade"] = (f"Comprar 2 comida a {identify(supplier)} por 1 moneda", supplier["id"])
            if p["food"] <= 1 or relation(supplier) < -10:
                result["steal"] = (f"Arriesgarse a robar 2 comida a {identify(supplier)}", supplier["id"])
    if len(result) == 1:
        move = rng.choice([place for place in PLACES if place != p["place"]])
        result["visit"] = (f"Reunirse con vecinos en {i18n.place_label(w, move)}", move)
    words = set(re.findall(r"[A-Za-z]+", p["motivation"]))
    named = sorted((q for q in people if q["id"] != pid and q.get("town")==p.get("town") and
                    any(n.split()[0] in words for n in [q["name"],*q.get("former_names",[])])),
                   key=lambda q: q["id"])
    if named:
        q = named[w["tick"] % len(named)]
        if result.get("talk", (None, None))[1] != q["id"]:
            result["seek"] = (f"Encontrarse con {q['name']} en {i18n.place_label(w, q['place'])} y hablar directamente",
                              (q["id"], q["place"]))
    if "civ" in w:
        result.update(progress.options(w,p))
    if "lands" in w:
        result.update(frontier.options(w,people,p))
    if p.get("town") == "Orbit":
        for task in (*GATHER, "build", "restore", "smelt", "generate"):
            result.pop(task,None)
        if "visit" in result:
            place = "Market" if p["place"]=="Commons" else "Commons"
            result["visit"] = (f"Reunirse con vecinos en {i18n.place_label(w, place)}", place)
    if "names" in w:
        result.update(naming.options(w,people,p))
    if "life" in w:
        result = life.choices(w, people, p, result)
    keys = list(result)
    rng.shuffle(keys)
    return {key: result[key] for key in keys}


def options(world, people, p):
    return {k: naming.display(world,v[0]) if k not in naming.ACTIONS else v[0]
            for k, v in _choices(world, people, p).items()}


def context(world, people, p):
    """Short public information and the resident's own strongest ties."""
    w = world
    own = p["relationships"]
    contacts = sorted((q for q in people if str(q["id"]) in own),
                      key=lambda q: -abs(own[str(q["id"])]))[:4]
    ties = ", ".join(f"{q['name'].split()[0]} {own[str(q['id'])]:+d} en {i18n.place_label(w, q['place'])}"
                     + (f" ({i18n.place_label(w, q['town'])})" if q.get("town")!=p.get("town") else "")
                     for q in contacts)
    votes = ", ".join(f"{i18n.place_label(w, k)} {v}" for k, v in w["votes"].items())
    stocks = ", ".join(f"{i18n.place_label(w, k)} {v}" for k, v in w["stocks"].items())
    return (f"Despensa común {w['food']}/{w['pantry_capacity']}, "
            f"madera {w['wood']}, piedra {w['stone']}, tesoro {w['treasury']}. "
            f"Fuentes: {stocks}. Cada turno se come 1 de comida (la despensa cubre la escasez si puede); "
            "el excedente personal por encima de 7 va a la despensa. Trabajar cuesta 15 de energía; "
            "jornal de 1 moneda por construir, minar o talar mientras haya fondos. Construir usa 2 de madera "
            "y 2 de piedra. Noche: recupera 12 de energía, paga 1 moneda de impuesto si tienes más de 2. "
            f"Ley de comida: {i18n.place_label(w, w['policy'])} ({POLICIES[w['policy']]}/6 compartida); "
            f"votación nocturna: {votes}. Tus vínculos: {ties or 'ninguno'}."
            + (progress.context(w,p) if "civ" in w else "")
            + (" "+frontier.context(w,p) if "lands" in w else "")
            + frontier.employment_report(w))


def _bond(person, partner, change):
    key = str(partner["id"])
    ties = person["relationships"]
    ties[key] = min(100, max(-100, ties.get(key, 0) + change))


def _interaction(rng, a, b, action, speech):
    """Exchange resources or words; return an event visible to both parties."""
    skill = ROLES.get(a["role"])
    if action == "talk":
        detail = "habló con"
        changes = (3, 6 if skill == "talk" else 3)
    elif action == "share" and a["food"] > 0:
        a["food"] -= 1
        b["food"] += 1
        detail = "dio 1 comida a"
        changes = (4, 12 if skill == "share" else 8)
    elif action == "trade" and a["coins"] >= 1 and b["food"] >= 3:
        a["food"] += 2
        a["coins"] -= 1
        b["food"] -= 2
        b["coins"] += 1
        detail = "compró 2 comida por 1 moneda a"
        changes = (2, 5 if skill == "trade" else 2)
    elif action == "steal":
        if b["food"] >= 2 and rng.random() < .60:
            a["food"] += 2
            b["food"] -= 2
            detail = "robó 2 comida a"
        else:
            detail = "no logró robar comida a"
        changes = (-5, -23)
    else:
        detail = f"no tuvo suministros para {action} con"
        changes = (0, 0)
    _bond(a, b, changes[0])
    _bond(b, a, changes[1])
    line = f"{a['name']} {detail} {b['name']}."
    if speech:
        line += f" {a['name'].split()[0]} dijo «{speech}»"
    return line


def _labor(w, p, action, target, events):
    """Settle one work order. A failed order costs no supplies or energy."""
    known = w.get("civ",{}).get("known",{})
    specialist = ROLES[p["role"]] == action
    tool = frontier.tool_bonus(p,action) if "lands" in w else 0
    if action == "build":
        project = w["projects"][target]
        p["place"] = project["place"]
        target_label = i18n.place_label(w, target)
        if min(w["wood"], w["stone"]) < 2:
            return f"No se pudo construir {target_label}; otros trabajadores usaron los últimos materiales."
        w["wood"] -= 2
        w["stone"] -= 2
        gain = (2 if specialist else 1) + tool
        project["progress"] += gain
        result = f"Añadió {gain} de trabajo a {target_label} usando 2 de madera y 2 de piedra."
        if project["progress"] >= project["goal"]:
            project["level"] += 1
            project["progress"] -= project["goal"]
            project["goal"] += 8
            if target == "Granary":
                w["pantry_capacity"] += 60
            events.append(f"{p['name']} terminó {target_label} nivel {project['level']}. "
                          f"{project['benefit']}.")
            result += f" Nivel {project['level']} completado."
    else:
        place, item, base = GATHER[action]
        p["place"] = place
        bonus = 2 if (action=="log" and "mill" in known) or (action=="mine" and "rail" in known) else 0
        gain = min(w["stocks"][place], base + bonus + 2 * specialist + tool - life.impairment(p))
        if item != "food":
            gain = min(gain, 1000 - w[item])
        place_label = i18n.place_label(w, place)
        item_label = i18n.label(item)
        if gain == 0:
            if "employment" in w:
                cause = "Fuente agotada" if not w["stocks"][place] else "Almacén lleno"
                return f"No se recogió {item_label} en {place_label}. {cause}."
            return f"No se recogió {item_label} en {place_label}. Fuente agotada o almacenes llenos."
        w["stocks"][place] -= gain
        if item == "food":
            shared = min(POLICIES[w["policy"]], gain - 1)
            w["food"] += shared
            p["food"] += gain - shared
            result = f"Recogió {gain} de comida en {place_label}, aportó {shared} a la despensa."
        else:
            w[item] += gain
            result = f"Entregó {gain} de {item_label} desde {place_label}."
    if tool:
        result += " " + frontier.wear(p,action).strip()
    cost = 11 if action in ("log","mine") and "bronze" in known else 15
    p["energy"] -= cost
    result += f" Gastó {cost} de energía."
    if action not in ("harvest", "fish"):
        if w["treasury"] > 0:
            p["coins"] += 1
            w["treasury"] -= 1
            result += " Ganó 1 moneda."
        else:
            result += " Tesoro vacío; sin jornal."
    return result


def _night(w, order, messages, events):
    votes = w["votes"]
    winners = [k for k, n in votes.items() if n == max(votes.values())]
    if len(winners) == 1 and winners[0] != w["policy"]:
        w["policy"] = winners[0]
        events.append(f"{i18n.place_label(w, w['policy'])} ganó la votación, con {max(votes.values())} de "
                      f"{sum(votes.values())} papeletas. {POLICIES[w['policy']]} de "
                      "cada seis raciones recogidas van ahora a la despensa.")
    elif any(votes.values()):
        events.append(f"Tras {sum(votes.values())} papeletas, {i18n.place_label(w, w['policy'])} sigue vigente.")
    w["ballots"].clear()
    w["votes"] = dict.fromkeys(POLICIES, 0)
    for p in order:
        if p["coins"] > 2:
            p["coins"] -= 1
            w["treasury"] += 1
            messages[p["id"]].append("Pagó 1 moneda de impuesto.")
        gain = min(12, 100 - p["energy"])
        p["energy"] += gain
        if gain:
            messages[p["id"]].append(f"Recuperó {gain} de energía durante la noche.")
    civ = w.get("civ",{})
    cooled = "cold" in civ.get("known",{}) and civ["power"]>=5
    spoiled = w["food"] // (40 if cooled else 10)
    w["food"] -= spoiled
    if spoiled:
        events.append(f"{spoiled} raciones se echaron a perder durante la noche.")


def _advance(w, rng, events):
    w["tick"] += 1
    w["phase"] = PHASES[w["tick"] % 4]
    w["day"] = 1 + w["tick"] // 4
    season = w["tick"] // 28 % 4
    if w["season"] != SEASONS[season]:
        w["season"] = SEASONS[season]
        events.append(f"Comienza {i18n.label(w['season'])} en Alderfall.")
    if w["phase"] == "Morning":
        w["weather"] = rng.choice(("Clear", "Clear", "Cloudy", "Windy", "Rain", "Storm",
                                   "Snow" if season == 3 else "Rain"))
        if w["weather"] in ("Snow", "Storm"):
            events.append(f"{i18n.label(w['weather'])} ralentiza la vuelta de peces y fruta.")
    rate = {"Orchards": (76, 85, 92, 38)[season], "Harbor": (66, 57, 54, 48)[season],
            "Woodlands": 39, "Quarry": 37}
    if w["weather"] in ("Snow", "Storm"):
        rate["Orchards"] //= 2
        rate["Harbor"] //= 2
    elif w["weather"] == "Rain":
        rate["Orchards"] += 12
    for project in w["projects"].values():
        if project["place"] in rate:
            rate[project["place"]] += 2 * project["level"]
    if "civ" in w:
        progress.yields(w,rate)
    for place, amount in rate.items():
        w["stocks"][place] = min(CAP[place], w["stocks"][place] + amount)


def _ledger(w, p, partner):
    out = {k: w[k] for k in ("food", "wood", "stone", "treasury", "pantry_capacity")}
    for name, project in w["projects"].items():
        for field in ("level", "goal", "progress"):
            out[f"{name} {field}"] = project[field]
    for key in ("stocks", "votes"):
        out.update({f"{name} {key}": v for name, v in w[key].items()})
    for q in (p, partner):
        if q is not None:
            for k in ("place", "energy", "food", "coins", "belief", "motivation"):
                out[f"{q['name']} · {k}"] = q[k]
            if partner is not None:
                other = p if q == partner else partner
                out[f"{q['name']} → {other['name']}"] = q["relationships"].get(str(other["id"]), 0)
    if "civ" in w:
        out.update(progress.ledger(w,p))
    if "lands" in w:
        out.update(frontier.ledger(w,p))
    return out


def resolve(world, people, decisions, audit=None, enable=False, registry=False, expansion=False,
            survival=False, employment=False):
    """Apply exactly one complete turn, returning effects, public events, links.

    Input must contain an allowed action for every resident. This preflight
    happens before mutating any state, so invalid model output can be retried.
    """
    w = world
    employment = employment or "employment" in w
    by_id = {p["id"]: p for p in people}
    if set(by_id) != set(decisions):
        raise ValueError("Se esperaba una decisión por persona")
    bindings, alternatives = {}, {}
    for pid, p in by_id.items():
        act = decisions[pid]["action"]
        available = _choices(w, people, p)
        if act not in available:
            raise ValueError(f"Acción no válida {act!r} para {pid}")
        bindings[pid] = available[act][1]
        if employment and act == "tend":
            fallback = decisions[pid].get("fallback", "")
            if fallback != "" and (fallback not in FALLBACKS or fallback not in available):
                raise ValueError(f"Alternativa no válida {fallback!r} para {pid}")
            alternatives[pid] = (fallback, available[fallback][1] if fallback else None)

    rng = random.Random(930001 + w["tick"])
    order = [by_id[i] for i in sorted(by_id)]
    rng.shuffle(order)
    if employment:
        w["employment"] = {}
    messages = {pid: [] for pid in by_id}
    events, links = [], []
    babies = []
    if "life" in w:
        w["life"]["gathered"] = 0
    counts = {}
    for rank, p in enumerate(order, start=1):
        pid = p["id"]
        decision, target = decisions[pid], bindings[pid]
        action = decision["action"]
        denial = ""
        if pid in alternatives:
            fallback, fallback_target = alternatives[pid]
            record = w["employment"].setdefault(target, frontier.job_counts())
            record["applications"] += 1
            blocked, denial = frontier.production_block(w, target)
            record[blocked or "filled"] += 1
            if blocked and fallback:
                action, target = fallback, fallback_target
        partner = by_id.get(target[0] if action == "seek" else target)
        if audit is not None:
            original = _ledger(w, p, partner)
        counts[action] = counts.get(action, 0) + 1
        if denial and action == "tend":
            result = denial + " No se gastó energía. No se eligió alternativa."
        elif action in naming.ACTIONS:
            result = ""
        elif action in life.ACTIONS:
            result = life.act(w, people, p, action, target, babies, events, messages, links)
        elif action in frontier.ACTIONS:
            result = frontier.act(w, people + babies, p, action, target, events)
        elif action in progress.ACTIONS:
            result = progress.act(w,p,action,target,events)
        elif action in GATHER or action == "build":
            result = _labor(w, p, action, target, events)
        elif action == "rest":
            gain = min(100 - p["energy"], _rest(w,p))
            p["energy"] += gain
            result = f"Descansó en {i18n.place_label(w, p['place'])}, recuperó {gain} de energía."
        elif action == "visit":
            p["place"] = target
            result = f"Viajó a {i18n.place_label(w, target)}."
        elif action == "vote":
            w["votes"][target] += 1
            w["ballots"][str(pid)] = target
            p["place"] = "Commons"
            result = f"Votó por {i18n.place_label(w, target)} en la Plaza."
        else:
            verb = action
            if action == "seek":
                target, p["place"] = target
                verb = "talk"
            result = _interaction(rng, p, by_id[target], verb, decision.get("speech", ""))
            messages[target].append(result)
            links.append({"actor": pid, "target": target, "detail": result})
        if denial and action != "tend":
            result = f"{denial} Alternativa {action}: {result}"
        if p.get("town") == "Orbit" and p["place"] not in ("Commons","Market","Harbor"):
            p["place"] = "Market"
        if result:
            messages[pid].insert(0, result)
        for field in ("belief", "motivation"):
            value = (decision.get(field) or "").strip()
            if value:
                p[field] = value
        if audit is not None:
            settled = _ledger(w, p, partner)
            audit[pid] = dict(rank=rank, seed=930001+w["tick"], target=target,
                              changes={k: [v, settled[k]] for k, v in original.items()
                                       if v != settled[k]})
            if pid in alternatives:
                audit[pid].update(target=bindings[pid], blocked=blocked,
                                  fallback=fallback, fallback_target=fallback_target,
                                  fallback_used=bool(blocked and fallback))
            if "life" in w or employment:
                audit[pid]["total"] = len(order)

    for p in order:
        extra = max(0, p["food"] - 7)
        if extra:
            p["food"] -= extra
            w["food"] += extra
            messages[p["id"]].append(f"Envió {extra} de excedente a la despensa.")
    helped = hungry = 0
    meal_order = order
    if employment:
        meal_seed = 1800001 + w["tick"]
        meal_order = [by_id[i] for i in sorted(by_id)]
        random.Random(meal_seed).shuffle(meal_order)
    for meal_rank, p in enumerate(meal_order, 1):
        if employment and audit is not None:
            audit[p["id"]].update(meal_rank=meal_rank, meal_seed=meal_seed)
        source = None
        if p["food"] > 0:
            p["food"] -= 1
            source = "personal"
            messages[p["id"]].append("Comió 1 ración.")
        elif w["food"] > 0:
            helped += 1
            source = "pantry"
            w["food"] -= 1
            messages[p["id"]].append("Comió de la despensa.")
        else:
            hungry += 1
            loss = min(12, p["energy"])
            p["energy"] -= loss
            messages[p["id"]].append(f"Sin comida. Perdió {loss} de energía.")
        if "life" in w:
            life.meal(p, source, messages)
    if hungry:
        events.append(f"La despensa se vació. {hungry} residentes se quedaron sin comida.")
    elif helped:
        events.append(f"La despensa atendió a {helped} residentes en este turno.")
    overflow = max(0, w["food"] - w["pantry_capacity"])
    if overflow:
        w["food"] -= overflow
        events.append(f"Almacén lleno. {overflow} raciones sobrantes se desperdiciaron.")
    if counts.get("steal"):
        events.append(f"Los residentes denunciaron {counts['steal']} intentos de robo.")
    if w["phase"] == "Night":
        _night(w, order, messages, events)
    if "civ" in w:
        progress.after_shift(w,order,counts,hungry,messages,events)
    if "names" in w:
        for entries in messages.values():
            entries[:] = [naming.display(w,entry) for entry in entries]
        for item in links:
            item["detail"] = naming.display(w,item["detail"])
        events[:] = [naming.display(w,event) for event in events]
        naming.settle(w,people + babies,decisions,bindings,messages,events,audit)
    if "life" in w:
        life.finish(w, people, babies, messages, events, links, hungry)
    _advance(w, rng, events)
    if enable and "civ" not in w:
        progress.begin(w,people,events)
    if expansion and "lands" not in w:
        frontier.begin(w,people)
    if employment:
        for name, site in w.get("lands", {}).items():
            if site["founded"] is not None:
                stats = w["employment"].setdefault(name, frontier.job_counts())
                stats["capacity"] = site["level"]
    if registry and "names" not in w:
        naming.begin(w,people)
    if survival and "life" not in w:
        life.begin(w, people, events)
        w["life"]["missed"] = hungry
        if "civ" in w:
            w["civ"]["missed"] = hungry
    effects = {pid: " ".join(parts) for pid, parts in messages.items()}
    return effects, events, links
