"""Physical health and voluntary family formation, applied at settled boundaries.

All transitions are deterministic given the public state and the chosen actions.
The first boundary enables these rules prospectively for an existing world.
"""
import random

import i18n

YEAR = 112
TARGET = 100
ACTIONS = {"forage", "call", "learn", "raise"}


def _person(p, born=0, parent=None):
    p.update(born=born, generation=parent["generation"] + 1 if parent else 1,
             parent=parent["id"] if parent else None, children=[], died=None, cause=None,
             health=100, nutrition=100, hunger=0, condition="Healthy", last_meal=None)
    p["birthday"] = born % YEAR if born else (p["id"] * 73) % YEAR
    p["lifespan"] = random.Random(92761 + p["id"]).randint(84, 100)


def begin(w, people, events):
    if "life" in w:
        return
    w["life"] = dict(since=w["tick"], births=0, deaths=0, target=TARGET,
                     next_id=max((p["id"] for p in people), default=0)+1,
                     year=w["tick"]//YEAR+1, missed=w.get("civ", {}).get("missed", 0),
                     gathered=0, memorial={}, retired_names=[])
    for p in people:
        _person(p)
    events.append("Ahora se registran la salud, la nutrición, el envejecimiento y las familias. Las comidas perdidas antes no conllevan penalizaciones retroactivas.")


def condition(health, nutrition, hunger):
    if health <= 0:
        return "Deceased"
    if health <= 25 or nutrition == 0:
        return "Critical"
    if health <= 55 or nutrition <= 28:
        return "Ill"
    if nutrition <= 64:
        return "Malnourished"
    return "Hungry" if hunger else "Healthy"


def impairment(p):
    status = p.get("condition")
    return 2 if status in ("Critical", "Ill") else int(status == "Malnourished")


def forecast(p, ate):
    """Single source of truth for physical outcomes and the model's risk display."""
    nutrition = max(0, min(100, p["nutrition"] + (8 if ate else -12)))
    hunger = 0 if ate else p["hunger"] + 1
    if ate:
        change = 4 if nutrition >= 56 else 0
    else:
        change = -12 if not nutrition else -6 if nutrition <= 28 else -2 if nutrition <= 64 else 0
    health = max(0, min(100, p["health"] + change))
    return health, nutrition, hunger, condition(health, nutrition, hunger)


def meal(p, source, messages):
    old_health, old_nutrition, prior = p["health"], p["nutrition"], p["condition"]
    p["last_meal"] = source
    health, nutrition, hunger, status = forecast(p, source is not None)
    p.update(health=health, nutrition=nutrition, hunger=hunger, condition=status)
    summary = f"Nutrición {old_nutrition}→{nutrition}, salud {old_health}→{health}."
    if hunger:
        if hunger == 1:
            summary += " 1 comida perdida seguida."
        else:
            summary += f" {hunger} comidas perdidas seguidas."
    if prior != status or hunger or health != old_health or old_nutrition != nutrition:
        messages[p["id"]].append(f"{summary} {i18n.label(status)}.")


def context(w, people, p):
    health, nutrition, _, status = forecast(p, False)
    after_food = forecast(p, True)
    penalty = impairment(p)
    detail = (f"Cuerpo: {i18n.label(p['condition'])}, salud {p['health']}/100, nutrición {p['nutrition']}/100, "
              f"comidas seguidas perdidas {p['hunger']}. Cada turno una ración de tu propia comida, "
              f"luego de la despensa si hay ({w['food']} para {len(people)} personas). "
              f"Si come: salud {after_food[0]}, nutrición {after_food[1]}. "
              f"Si no come: pierde hasta 12 de energía, salud {health}, nutrición {nutrition} ({i18n.label(status)}). "
              "El hambre continúa con cero de energía. Cero de salud significa muerte permanente. "
              "Hablar y reunirse solo cambia los vínculos. Una promesa no entrega comida. "
              "Cosechar y pescar requieren 15 de energía.")
    if penalty:
        detail += f" La mala salud reduce la recolección en {penalty} y el descanso en {8*penalty} de energía."
    if p["parent"] or p["children"]:
        family = {q["id"]:q for q in people}
        if p["parent"]:
            parent = family.get(p["parent"])
            detail += f" Madre o padre: {parent['name'] if parent else 'fallecido'}."
        if p["children"]:
            living = [family[pid] for pid in p["children"] if pid in family]
            detail += " Hijos vivos: " + (", ".join(
                f"{q['name']} edad {q['age']} comida {q['food']} ({i18n.label(q['condition'])})"
                for q in living[:4]) or "ninguno") + "."
    if "aid" in w["life"] and w["tick"] == w["life"]["since"]:
        detail += " " + w["life"]["aid"] + " Ya entregado, incluido en los saldos actuales."
    return detail


def _vacancy(w, people, p):
    town = p.get("town", "Alderfall")
    capacity = w.get("lands", {}).get(town, {}).get("capacity", TARGET)
    return (len(people) < w["life"]["target"]
            and sum(q.get("town", "Alderfall") == town for q in people) < capacity)


def _supplied(w, p):
    return p["food"] >= 3 or w["food"] >= 3


def choices(w, people, p, options):
    """Restrict dependents to age-appropriate actions. Never choose for an agent."""
    age = p["age"]
    if age < 18:
        allowed = {"rest"} if age < 6 else {"rest", "talk", "share", "rename"}
        options = {key: value for key, value in options.items() if key in allowed}
        adults = [q for q in people if q["age"] >= 18 and q.get("town") == p.get("town")]
        if adults:
            adult = min(adults, key=lambda q: (q["id"] != p["parent"], q["place"] != p["place"], q["id"]))
            options["call"] = (f"Pedir cuidados a {adult['name']}. Podría compartir en un turno posterior", adult["id"])
        if age >= 6:
            options["learn"] = (f"Practicar habilidades de {i18n.label(p['vocation']).lower()} y ganar experiencia", None)
    elif (p["health"] >= 75 and p["nutrition"] >= 76 and p["energy"] >= 15
          and _supplied(w, p) and _vacancy(w, people, p)
          and w["tick"] >= p.get("next_family", 0)):
        options["raise"] = ("Acoger y criar a un recién nacido. Una cama libre, 15 de energía y 2 raciones "
                            "de tu comida sobrante o de la despensa. El bebé necesitará comida cada turno", None)
    if age >= 6 and not p["food"] and p.get("town") != "Orbit":
        sites = [k for k in ("Orchards", "Harbor") if w["stocks"][k]]
        if sites:
            site = max(sites, key=lambda k:w["stocks"][k])
            options["forage"] = (f"Recoger 1 ración personal en {i18n.label(site)} si quedan existencias. "
                                 "Ocupa este turno, sin energía", site)
    return options


def _new_name(w, people, parent, pid):
    """Generate a new given name without taking a living or historical alias."""
    from society import FAMILIES
    reserved = list(w["life"]["retired_names"])
    reserved.extend(name for q in people for name in [q["name"], *q.get("former_names", [])])
    names = w.get("names", {})
    reserved.extend(names.get("labels", {}).values())
    reserved.extend(b["new"] for b in names.get("pending", {}).values())
    used = {name.split()[0].casefold() for name in reserved}
    roots = ("Al", "Ar", "Av", "Bri", "Ca", "Da", "El", "Fin", "Hal", "Il", "Jo", "Jun",
             "Ke", "Ki", "Len", "Lu", "Ma", "Mi", "Na", "No", "Or", "Per", "Ra", "Sa",
             "Sil", "Tal", "Te", "Va", "Vi", "Ya", "Zo")
    endings = ("an", "en", "in", "on", "a", "ia", "is", "rin", "el", "li", "ora", "ra", "wen", "yn")
    rng = random.Random(429 + pid)
    family = parent["name"].split()[-1] if " " in parent["name"] else rng.choice(FAMILIES)
    first = rng.choice(roots) + rng.choice(endings)
    while first.casefold() in used:
        first += rng.choice(endings)
    return f"{first} {family}"


def _birth(w, people, p, babies, events, messages, links):
    from society import ROLES, TRAITS
    if not _vacancy(w, people + babies, p) or not _supplied(w, p):
        return "No se pudo acoger a un niño. No quedaban camas ni raciones disponibles. No se gastó nada."
    life = w["life"]
    pid = life["next_id"]
    life["next_id"] += 1
    tick = w["tick"] + 1
    rng = random.Random(31977 + pid)
    name = _new_name(w, people + babies, p, pid)
    child = dict(id=pid, name=name, original_name=name, former_names=[], role="Child",
                 trait=rng.choice(TRAITS), age=0, place=p["place"], town=p.get("town", "Alderfall"),
                 energy=75, food=2, coins=0, tool=None, expertise=[0, 0, 0],
                 belief=p["belief"], motivation=f"Aprender de {p['name']} y encontrar mi propio camino",
                 relationships={str(p["id"]):50}, vocation=rng.choice([p["role"], rng.choice(list(ROLES))]))
    _person(child, born=tick, parent=p)
    babies.append(child)
    p["children"].append(pid)
    p["relationships"][str(pid)] = 60
    p["next_family"] = tick + YEAR
    p["energy"] -= 15
    source = p if p["food"] >= 3 else w
    source["food"] -= 2
    life["births"] += 1
    detail = (f"{name} nació en {i18n.place_label(w, p.get('town','Alderfall'))} de {p['name']} "
              f"(generación {child['generation']}).")
    messages[pid] = [detail, f"Recibió dos raciones y aprendió una primera creencia de {p['name']}."]
    events.append(detail)
    links.append(dict(actor=p["id"], target=pid, detail=detail))
    return detail + " Gastó 15 de energía y transfirió 2 raciones " + ("personales" if source is p else "públicas") + "."


def act(w, people, p, action, target, babies, events, messages, links):
    if action == "forage":
        if not w["stocks"][target]:
            return f"No se pudo recoger. Otros agotaron {i18n.label(target)}."
        w["stocks"][target] -= 1
        p["place"] = target
        p["food"] += 1
        w["life"]["gathered"] += 1
        return f"Recogió 1 ración personal en {i18n.label(target)}. Ocupó el turno y no gastó energía."
    if action == "call":
        adult = next(q for q in people if q["id"] == target)
        if p.get("town") == adult.get("town"):
            p["place"] = adult["place"]
        detail = f"{p['name']} pidió cuidados y comida a {adult['name']}."
        links.append(dict(actor=p["id"], target=target, detail=detail))
        messages[target].append(detail)
        return detail
    if action == "learn":
        i = (p["id"]+w["tick"]) % 3
        p["expertise"][i] += 1
        return f"Practicó habilidades de {i18n.label(p['vocation']).lower()}. Ganó 1 de experiencia en {('bienestar','industria','conocimiento')[i]}."
    return _birth(w, people, p, babies, events, messages, links)


def finish(w, people, babies, messages, events, links, missed):
    """Apply birthdays and death after the last action, then distribute estates."""
    life = w["life"]
    tick = w["tick"] + 1
    life.update(year=tick//YEAR + 1, missed=missed)
    living, dead = {}, []
    for p in sorted(people, key=lambda q:q["id"]):
        pid = p["id"]
        if tick % YEAR == p["birthday"]:
            p["age"] += 1
            messages[pid].append(f"Cumplió {p['age']} años.")
            if p["age"] == 18:
                p["role"] = p.pop("vocation")
                detail = f"{p['name']} alcanzó la mayoría de edad y se convirtió en {i18n.label(p['role']).lower()}."
                messages[pid].append(detail)
                events.append(detail)
        if p["health"] <= 0 or p["age"] >= p["lifespan"]:
            cause = "starvation" if p["health"] <= 0 else "old age"
            p.update(died=tick, cause=cause, health=0, energy=0, condition="Deceased")
            life["deaths"] += 1
            life["memorial"][str(pid)] = tick
            life["retired_names"].extend([p["name"], *p.get("former_names", [])])
            detail = f"{p['name']} murió de {i18n.label(cause)} a los {p['age']} años."
            messages[pid].append(detail)
            events.append(detail)
            dead.append(p)
        else:
            living[pid] = p
    living.update({p["id"]:p for p in babies})
    for p in dead:
        pid = p["id"]
        heir = next((living[i] for i in p["children"] if i in living), None)
        coins, food = p["coins"], p["food"]
        p.update(coins=0, food=0)
        if heir:
            heir["coins"] += coins
            portion = min(food, 7-heir["food"])
            heir["food"] += portion
            food -= portion
            detail = f"{heir['name']} heredó {coins} monedas y {portion} raciones de {p['name']}."
            messages[heir["id"]].append(detail)
            messages[pid].append(detail)
            links.append(dict(actor=pid, target=heir["id"], detail=detail))
        else:
            w["treasury"] += coins
            messages[pid].append(f"Devolvió {coins} monedas al tesoro.")
        if food:
            added = min(food, max(0, w["pantry_capacity"] - w["food"]))
            w["food"] += added
            messages[pid].append(f"Devolvió {added} raciones a la despensa. {food-added} se echaron a perder.")
        for member in [p["parent"], *p["children"]]:
            if member in living:
                messages[member].append(f"{p['name']} murió de {i18n.label(p['cause'])}.")
    people.extend(babies)
    if life["gathered"]:
        events.append(f"Los residentes recogieron {life['gathered']} raciones de emergencia.")
    if not living:
        events.append("El último residente ha muerto. El registro histórico sigue disponible.")
