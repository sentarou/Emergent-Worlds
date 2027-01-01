"""Optional naming decisions, settled after ordinary work and conversations.

Canonical keys identify the same subjects for the entire simulation. Public
names are presentation labels. Personal names belong only to their owners.
All registry state is JSON data. Historical decisions remain in the archive.
"""
from functools import lru_cache
import re
import unicodedata

import i18n
import frontier
import progress

ACTIONS = {"rename", "propose", "support", "oppose"}
THRESHOLD = 5
VOTING_SHIFTS = 6
QUIET_SHIFTS = 112
MAX_PENDING = 3
TECHNOLOGIES = {v["name"]: key for key, v in progress.CATALOG.items()}


def begin(w, people):
    """Open a registry while retaining every existing name and gameplay key."""
    if "names" in w:
        return
    from society import PLACES
    keys = ["Alderfall", *PLACES, *w["projects"], *w["votes"],
            *TECHNOLOGIES, *w.get("lands", {})]
    w["names"] = dict(since=w["tick"], labels={k: k for k in keys},
                      pending={}, records=[], cooldowns={}, retired=[])
    for p in people:
        p.setdefault("original_name", p["name"])
        p.setdefault("former_names", [])
    _register(w, people)


def _register(w, people):
    """Register a tool design on first manufacture, even if every kit later wears out."""
    labels = w["names"]["labels"]
    for key in w.get("lands", {}):
        labels.setdefault(key, key)
    for p in people:
        if p.get("tool"):
            key = p["tool"]["name"]
            labels.setdefault(key, key)


@lru_cache(maxsize=16)
def _matcher(tokens):
    choices = sorted(tokens, key=lambda s: (-len(s), s))
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, choices)) + r")(?!\w)")


def display(w, text):
    """Render canonical public names in newly generated text, never in old records."""
    state = w.get("names")
    if not state:
        return text
    labels = state["labels"]
    if not any(k != v for k, v in labels.items()):
        return text
    pattern = _matcher(frozenset(labels) | frozenset(labels.values()))
    return pattern.sub(lambda m: labels.get(m[0], m[0]), text)


def _eligible(w, key):
    if key in TECHNOLOGIES:
        return TECHNOLOGIES[key] in w.get("civ", {}).get("known", {})
    if key in w.get("lands", {}):
        return w["lands"][key].get("founded") is not None
    return True


def options(w, people, p):
    """Two rotating personal opportunities and at most two nominations per shift."""
    state = w.get("names")
    if not state:
        return {}
    pid, now = p["id"], w["tick"]
    elapsed = now - state["since"]
    position = sorted(q["id"] for q in people).index(pid)
    slot = (position - 2 * elapsed) % len(people)
    pending, labels = state["pending"], state["labels"]
    choices = {}
    own = f"person:{pid}"
    if slot < 2 and now >= state["cooldowns"].get(own, 0):
        choices["rename"] = (f"Elegir un nombre personal nuevo para ti, actualmente {p['name']}. "
                             "Explica por qué y pon solo el nombre nuevo en el discurso.", own)
    public_slot = slot - len(people) // 2
    if 0 <= public_slot < min(2, MAX_PENDING - len(pending)):
        keys = sorted((k for k in labels if _eligible(w, k) and k not in pending
                       and now >= state["cooldowns"].get(k, 0)),
                      key=lambda k: (k != "Alderfall", k))
        if public_slot < len(keys):
            key = keys[(elapsed * 2 + public_slot) % len(keys)]
            choices["propose"] = (f"Sugerir un nombre nuevo para {i18n.place_label(w, key)} para una votación pública. "
                                  "Explica por qué y pon solo el nombre nuevo en el discurso.", key)
    ballots = [k for k, b in sorted(pending.items())
               if pid != b["proposer"] and pid not in b["yes"] and pid not in b["no"]
               and now < b["deadline"]]
    if ballots and position % 4 == elapsed % 4:
        key = ballots[(position // 4 + elapsed) % len(ballots)]
        b = pending[key]
        description = (f"la propuesta de renombrar {i18n.place_label(w, b['old'])} a {b['new']} "
                       f"({len(b['yes'])} a favor, {len(b['no'])} en contra). "
                       f"Motivo del proponente: «{b['reason'][:120]}»")
        choices["support"] = ("Apoyar " + description, key)
        choices["oppose"] = ("Oponerse a " + description, key)
    return choices


def _normalize(value):
    return " ".join(unicodedata.normalize("NFC", value).split())


def _fold(value):
    return unicodedata.normalize("NFKC", value).replace("’", "'").casefold()


def _invalid(state, people, name, owner):
    if not 2 <= len(name) <= 32 or len(name.split()) > 4:
        return "Usa de una a cuatro palabras que sumen entre 2 y 32 caracteres."
    if any(not part or not all(ch.isalpha() for ch in part)
           for part in re.split(r"[- '’]", name)):
        return "Usa letras con espacios, guiones o apóstrofes entre ellas."
    labels = state["labels"]
    public = [*labels, *labels.values(), *frontier.TOOLS, *state["retired"],
              *(b["new"] for b in state["pending"].values())]
    reserved = {_fold(v) for v in public}
    full = _fold(name)
    first = full.split()[0]
    if full in reserved:
        return "Ese nombre público ya está en uso, reservado o pendiente."
    if owner and _matcher(frozenset(labels)).search(name):
        return "Un nombre personal no puede contener el nombre de un lugar o proyecto público."
    for p in people:
        for previous in (p["name"], p["original_name"], *p["former_names"]):
            identity = _fold(previous)
            alias = identity.split()[0]
            if full == identity or (p["id"] != owner and (full == alias or owner and first == alias)):
                return "Ese nombre o nombre de pila ya pertenece a un residente."
    return ""


def _record(state, proposal, pid, tick, status, reason, detail):
    rec = {k: proposal[k] for k in ("key", "old", "new", "origin", "proposer")}
    rec.update(pid=pid, tick=tick, status=status, reason=reason, detail=detail,
               yes=len(proposal["yes"]), no=len(proposal["no"]))
    state["records"].append(rec)
    return rec


def settle(w, people, decisions, bindings, messages, events, audit=None):
    """Tally all voluntary votes before deciding a proposal, never mid-shift."""
    if "names" not in w:
        return []
    state = w["names"]
    state["records"] = []
    tick = w["tick"] + 1
    pending, labels = state["pending"], state["labels"]
    _register(w, people)
    by_id = {p["id"]: p for p in people}
    for pid in sorted(decisions):
        d = decisions[pid]
        action = d["action"]
        if action not in ACTIONS:
            continue
        p, key = by_id[pid], bindings[pid]
        old = p["name"] if action == "rename" else labels.get(key, key)
        new = _normalize(d.get("speech") or "")
        reason = (d.get("reason") or "").strip()
        ballot = action in ("support", "oppose")
        proposal = (pending.get(key) if ballot else None) or dict(
            key=key, old=old, new=new, origin=tick, proposer=pid, reason=reason,
            deadline=tick + VOTING_SHIFTS, yes=[], no=[])
        error = ""
        if not reason:
            error = "Se requiere una explicación."
        elif action == "rename" and key != f"person:{pid}":
            error = "Solo un residente puede cambiar su propio nombre."
        elif action == "propose" and (key not in labels or not _eligible(w, key)
                                      or key in pending or len(pending) >= MAX_PENDING):
            error = "Este asunto no está disponible para nominación."
        elif not ballot:
            if state["cooldowns"].get(key, 0) > w["tick"]:
                error = "Este nombre sigue en su período de espera."
            elif new and any(_fold(new) == _fold(old) or _fold(new).split()[0] == _fold(old).split()[0]
                             for old in w.get("life", {}).get("retired_names", [])):
                error = "Ese nombre está reservado para un residente en el memorial."
            else:
                error = _invalid(state, people, new, pid if action == "rename" else None)
        elif (key not in pending or not proposal["origin"] < tick <= proposal["deadline"]
              or pid == proposal["proposer"] or pid in proposal["yes"] or pid in proposal["no"]):
            error = "Solo se permite un voto independiente por residente."

        if error:
            status, detail = "failed", f"Falló la acción de nombramiento. {error}"
        elif action == "rename":
            p["former_names"].append(old)
            p["name"] = new
            state["cooldowns"][key] = tick + QUIET_SHIFTS
            status, detail = "accepted", f"{old} eligió el nombre {new}. {reason}"
            events.append(detail)
        elif action == "propose":
            pending[key] = proposal
            status = "proposed"
            detail = f"{p['name']} propuso renombrar {i18n.place_label(w, old)} a {new}. {reason}"
            events.append(detail)
        else:
            proposal["yes" if action == "support" else "no"].append(pid)
            status = action
            side = "a favor de" if action == "support" else "en contra de"
            detail = f"{p['name']} votó {side} renombrar {i18n.place_label(w, proposal['old'])} a {proposal['new']}."
        record = _record(state, proposal, pid, tick, status, reason, detail)
        if messages[pid] and not messages[pid][0]:
            messages[pid][0] = detail
        else:
            messages[pid].insert(0, detail)
        if audit is not None:
            row = audit.setdefault(pid, {})
            row["naming"] = record
            if status == "accepted":
                row.setdefault("changes", {})[f"{old} · name"] = [old, new]

    for key in sorted(pending):
        b = pending[key]
        yes, no = len(b["yes"]), len(b["no"])
        if yes >= THRESHOLD and yes > no:
            status = "accepted"
            state["retired"].append(b["old"])
            labels[key] = b["new"]
        elif no >= THRESHOLD and no > yes:
            status = "rejected"
        elif tick >= b["deadline"]:
            status = "expired"
        else:
            continue
        state["cooldowns"][key] = tick + (QUIET_SHIFTS if status == "accepted" else 12)
        del pending[key]
        outcome = {"accepted": "aceptada", "rejected": "rechazada", "expired": "caducada"}[status]
        detail = (f"La propuesta de renombrar {i18n.place_label(w, b['old'])} a {b['new']} fue {outcome} "
                  f"con {yes} a favor y {no} en contra.")
        _record(state, b, b["proposer"], tick, status, b["reason"], detail)
        events.append(detail)
        if b["proposer"] in messages:
            messages[b["proposer"]].append(detail)
    return state["records"]
