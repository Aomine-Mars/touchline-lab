"""Touchline Lab deterministic squad intelligence over captured senior-player records."""
from __future__ import annotations
from collections import Counter
from math import isfinite

FORMATIONS = {
    "4231": ("4-2-3-1 DM", ("GK","DL","DC","DC","DR","DM","DM","AML","AMC","AMR","ST")),
    "433": ("4-3-3 DM", ("GK","DL","DC","DC","DR","DM","MC","MC","AML","AMR","ST")),
    "442d": ("4-4-2 diamond", ("GK","DL","DC","DC","DR","DM","MC","MC","AMC","ST","ST")),
    "442": ("4-4-2", ("GK","DL","DC","DC","DR","ML","MC","MC","MR","ST","ST")),
    "343": ("3-4-3", ("GK","DC","DC","DC","WBL","MC","MC","WBR","AML","AMR","ST")),
    "352": ("3-5-2", ("GK","DC","DC","DC","WBL","DM","MC","MC","WBR","ST","ST")),
}
LABELS = {"GK":"GK","DL":"LB","DC":"CB","DR":"RB","DM":"DM","MC":"CM","ML":"LM","MR":"RM",
          "AMC":"AM","AML":"LW","AMR":"RW","ST":"ST","WBL":"LWB","WBR":"RWB"}
SENIOR = {"first team", "loaned in"}
CONDITION_LOW, CONDITION_CAUTION = 85, 90
JADED_HIGH, JADED_CAUTION, SHARPNESS_LOW = 300, 200, 70
FAMILIARITY_MIN = 15


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) else None


def percent(value):
    n = number(value)
    return n if n is not None and 0 <= n <= 100 else None


def display(value):
    return f"{value:g}"


def availability(p):
    condition, sharpness, jaded = percent(p.get("condition")), percent(p.get("sharpness")), number(p.get("jadedness"))
    injured = bool(p.get("injury"))
    rest, caution, unknown = [], [], []
    if injured:
        rest.append("Recorded injury")
    elif "injury" not in p:
        unknown.append("Injury status unknown")
    if condition is None:
        unknown.append("Condition unknown")
    elif condition < CONDITION_LOW:
        rest.append(f"Condition {display(condition)}% (<85%)")
    elif condition < CONDITION_CAUTION:
        caution.append(f"Condition {display(condition)}% (<90%)")
    if jaded is None:
        unknown.append("Jadedness unknown")
    elif jaded > JADED_HIGH:
        rest.append(f"Jadedness {display(jaded)} (>300)")
    elif jaded > JADED_CAUTION:
        caution.append(f"Jadedness {display(jaded)} (>200)")
    if sharpness is None:
        unknown.append("Sharpness unknown")
    elif sharpness < SHARPNESS_LOW:
        caution.append(f"Sharpness {display(sharpness)}% (<70%)")
    state = "injured" if injured else "rest" if rest else "unknown" if unknown else "caution" if caution else "ready"
    return {"availability": state, "reasons": rest+caution+unknown,
            "condition": condition, "sharpness": sharpness, "jadedness": jaded, "injured": injured}


def eligible(p, position):
    familiarity = number(p.get("positions", {}).get(position))
    return familiarity is not None and FAMILIARITY_MIN <= familiarity <= 20


def usable(p):
    return p["availability"] in ("ready", "caution")


def rating(p, pos):
    """Transparent positional ability heuristic; not an FM role score or prediction."""
    ca = p["ca"]
    if ca is None:
        return None
    return round(.75 * ca / 2 + .25 * p["positions"][pos] * 5, 1)


def rank_key(p, pos, readiness=False):
    score = rating(p, pos)
    return ((0 if p["availability"] == "ready" else 1) if readiness else 0,
            score is None, -(score or 0), -p["positions"][pos], str(p["name"]).casefold(), p["unique_id"])


def candidate(p, pos):
    return {k:p[k] for k in ("unique_id","name","ca","age","status","availability","condition")} | {
        "familiarity":p["positions"][pos], "score":rating(p,pos)}


def coverage(players, slots):
    """Maximum distinct-player coverage using augmenting paths, not an optimal XI.
    Each player may fill only one slot. Earlier slots (first XI before reserve) take precedence.
    """
    candidates = [[p["unique_id"] for p in sorted(
        (p for p in players if eligible(p, pos)), key=lambda p: rank_key(p,pos))] for pos in slots]
    owner, assigned = {}, {}
    def fill(i, visited):
        for uid in candidates[i]:
            if uid in visited:
                continue
            visited.add(uid)
            prev = owner.get(uid)
            if prev is None or fill(prev, visited):
                owner[uid] = i
                assigned[i] = uid
                return True
        return False
    for i in range(len(slots)):
        fill(i, set())
    return {"filled":len(assigned), "required":len(slots),
            "unfilled":[LABELS[slots[i]] for i in range(len(slots)) if i not in assigned]}


def build_report(raw_players, game_date, formation="4231", snapshot_id=None):
    if formation not in FORMATIONS:
        raise ValueError("Unsupported formation")
    label, slots = FORMATIONS[formation]
    demand = Counter(slots)
    players = []
    seen = set()
    for p in raw_players:
        if p.get("status") not in SENIOR or p.get("unique_id") is None or p["unique_id"] in seen:
            continue
        seen.add(p["unique_id"])
        ca = number(p.get("ca"))
        ca = ca if ca is not None and 1 <= ca <= 200 else None
        positions = p.get("positions")
        positions = positions if isinstance(positions, dict) else {}
        players.append({"unique_id":p["unique_id"],"name":p.get("name") or f"Player {p['unique_id']}",
                        "position":p.get("position"),"positions":positions,"status":p["status"],
                        "age":p.get("age"),"ca":ca, **availability(p)})
    order = {"injured":0,"rest":1,"unknown":2,"caution":3,"ready":4}
    players.sort(key=lambda p:(order[p["availability"]],p["condition"] is None,p["condition"] or 0,str(p["name"]).casefold()))
    counts = {s:sum(p["availability"]==s for p in players) for s in order}
    available = [p for p in players if usable(p)]
    owned = [p for p in players if p["status"]=="first team"]
    structural = coverage(players, slots+slots)
    owned_coverage = coverage(owned, slots+slots)
    matchday = coverage(available, slots)
    depth, recruitment, alternatives = [], [], []
    for pos, required in demand.items():
        all_options = sorted((p for p in players if eligible(p,pos)),key=lambda p:rank_key(p,pos))
        fit = sorted((p for p in all_options if usable(p)),key=lambda p:rank_key(p,pos,True))
        permanent = [p for p in all_options if p["status"]=="first team"]
        need = required*2
        depth.append({"position":pos,"label":LABELS[pos],"starters":required,"target":need,
                      "total":len(all_options),"owned":len(permanent),"available":len(fit),
                      "candidates":[candidate(p,pos) for p in all_options],
                      "matchday_candidates":[candidate(p,pos) for p in fit]})
        # Recruitment considers structural coverage, not temporary injury/fatigue.
        if len(all_options)<required:
            level,priority,why="critical",0,f"Only {len(all_options)} accomplished options for {required} starting slots."
        elif len(all_options)<need:
            level,priority,why="high",1,f"{len(all_options)}/{need} senior options for starter and reserve coverage."
        elif len(permanent)<need:
            level,priority,why="monitor",2,f"{len(permanent)}/{need} current first-team (non-loan-in) options; loan dependence."
        else:
            continue
        recruitment.append({"position":pos,"label":LABELS[pos],"level":level,"priority":priority,"reason":why})
    recruitment.sort(key=lambda r:(r["priority"],r["label"]))
    # Each row is a separate contingency, not a simultaneous lineup assignment.
    for p in players:
        if p["availability"] not in ("injured","rest","unknown"):
            continue
        options=[]
        for pos in demand:
            if not eligible(p,pos):
                continue
            choices=sorted((a for a in available if a["unique_id"]!=p["unique_id"] and eligible(a,pos)),
                           key=lambda a:rank_key(a,pos,True))
            options.append({"position":LABELS[pos],"candidates":[candidate(a,pos) for a in choices[:3]]})
        alternatives.append({"unique_id":p["unique_id"],"name":p["name"],"state":p["availability"],
                             "reasons":p["reasons"],"positions":options})
    return {"formation":formation,"formation_label":label,"game_date":game_date,"snapshot_id":snapshot_id,
            "players":players,"counts":counts,"depth":depth,"recruitment":recruitment,"alternatives":alternatives,
            "coverage":{"matchday":matchday,"structural":structural,"owned":owned_coverage}}


def advice_catalog(report):
    """Fact-checked actions. A local model may order IDs, never generate player facts."""
    counts, cov = report["counts"],report["coverage"]
    actions=[]
    def add(id, title, detail):
        actions.append({"id":id,"title":title,"detail":detail})
    if counts["injured"]:
        names=", ".join(p["name"] for p in report["players"] if p["availability"]=="injured")
        add("injuries","Keep injured players out",f"Recorded injuries: {names}. Confirm recovery in FM before selection.")
    if counts["rest"]:
        names=", ".join(p["name"] for p in report["players"] if p["availability"]=="rest")
        add("rest","Rotate high-risk players",f"{counts['rest']} non-injured players trigger rest thresholds: {names}. Capture again before kickoff.")
    if cov["matchday"]["filled"]<cov["matchday"]["required"]:
        add("coverage","Resolve the matchday coverage gap",
            f"Only {cov['matchday']['filled']}/{cov['matchday']['required']} slots have distinct verified usable senior players. "
            "Review shape, recovery and eligible academy options manually; do not force a flagged player into the XI.")
    if counts["unknown"]:
        add("unknown","Verify incomplete fitness data",f"{counts['unknown']} players are missing a required fitness signal; check the game before selection.")
    if counts["caution"]:
        add("caution","Manage marginal fitness",f"{counts['caution']} players are usable with cautions. Prefer ready alternatives and recheck before kickoff.")
    if report["recruitment"]:
        top=report["recruitment"][:3]
        add("recruitment","Review structural recruitment needs","; ".join(f"{p['label']}: {p['reason']}" for p in top))
    if cov["structural"]["filled"]<cov["structural"]["required"]:
        add("overlap","Check overlapping positional cover",f"Distinct starter-and-reserve coverage is {cov['structural']['filled']}/{cov['structural']['required']}; versatile players cannot cover two slots at once.")
    add("recheck","Recheck the squad before kickoff","The report is based on the last captured game date, not a forecast of recovery or a guaranteed XI.")
    return actions
