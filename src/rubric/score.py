"""Support scores (RUBRIC.md §2–5).

score(doc, warnings=None) -> {
    "rubric": "0.4",
    "claims": {"C1": {"score": 94, "band": "high", "dots": {"support": "green", ...}, "problems": ["P3", ...],
                      "costs": {"P3": 6, ...}, "inherited": {"P5": ["C2"], ...}}, ...},
    "assumptions": ["C24", ...],                 # not scored
    "claimset": {"score": 74, "band": "medium", "dots": {...}, "problems": [...], "principal": [...], "lowest": "C6",
                 "lowest_score": 60, "lowest_problems": [...]} or None when no principal claim is scored,
    "problems": {"P1": {"check", "group", "cost", "claims", "arises_in", "objects", "text", "fix"}, ...},
}

`warnings` are the claimset validator's warnings for the file ([{rule, where, message}], its published validation
report), when given: warning 17 decides `numbers_without_results`, and a limitation with warning 46 (it restates the
declared competing interest) costs nothing.

A problem in "problems" is one aggregated problem (§3.6) over the principal claims and what they rest on (then over the
other claims); its "cost" is the most it costs any one claim, "claims" every claim it lowers and "arises_in" the claims
it is found on. A claim lists the problems that reach it, with what each costs that claim under "costs", and under
"inherited" the ones it has from what it rests on, with the claims they arise in. The claimset's score is the mean of
its principal claims' (§5); "problems" of the claimset are every problem open in its principal claims, for the
explanation.

A claimset file holds its descriptive fields in `study` and its publication fields in `entry` (claimset v0.47), or
both in one `paper` object (claimset v0.46 and earlier); study_of() and entry_of() read either.
"""

import json
import re
from importlib import resources

RUBRIC = json.loads(resources.files(__package__).joinpath("rubric.json").read_text(encoding="utf-8"))
VERSION = RUBRIC["version"]
CHECKS = RUBRIC["checks"]
GROUPS = [g["name"] for g in RUBRIC["groups"]]

EVIDENCE_KINDS = {"empirical_quant", "empirical_qual", "empirical_obs", "simulation", "demonstration"}
OBSERVATION_KINDS = {"empirical_quant", "empirical_obs", "simulation"}       # evidence whose observations are cited
SPECIFIC = re.compile(r"\.R\d+$|\.T\d+\.[rc]\d+$|#row=")     # a result entry, a table row or column (0.13), data rows
STUDIED_ROLES = {"subject", "baseline"}
INFERENTIAL = {"associational", "causal", "mechanistic", "predictive"}
SUPPORT_WORDS = {"evidence": "evidence",
                 "evidence_unspecified": "evidence named without the observations the claim reports",
                 "argument_from_claims": "a recommendation or a design choice argued from other claims",
                 "formal_checked": "a checked proof", "formal_unchecked": "an unchecked proof",
                 "formal_disputed": "a disputed proof", "cited": "cited work only",
                 "cited_text": "cited work read in full, the passage given as text without a captured copy",
                 "cited_full_text": "cited work read in full, without the passage it rests on",
                 "cited_claim": "a cited claim published on EntryLib", "consensus": "consensus only",
                 "argument": "argument only", "expert_judgement": "expert judgement only",
                 "argument_checked": "a checked interpretation", "argument_disputed": "a disputed interpretation",
                 "unstated": "no stated support"}
TERM = re.compile(r"\[\[[^\]:]+:([^\]]*)\]\]")
#: The global ID of a claim published on EntryLib, with or without its version (entrylib:2026.000014@v2#C3).
CLAIM_ID = re.compile(r"^(?:entrylib:|doi:10\.\d{4,9}/claimset\.)\d{4}\.\d{6,}(?:@v[1-9]\d*)?#C\d+$")
MATH = re.compile(r"\$\$.+?\$\$|\$[^$]+\$|\\\(.+?\\\)", re.S)


def band(value):
    """The band of a score: high, medium or low (§4.1)."""
    if value is None:
        return None
    for b in RUBRIC["bands"]:
        if value >= b["min"]:
            return b["name"]
    return RUBRIC["bands"][-1]["name"]


def _dot(points):
    d = RUBRIC["dots"]
    return "green" if points <= d["green_max"] else "amber" if points <= d["amber_max"] else "red"


def _list(x):
    return x if isinstance(x, list) else []


def _dict(x):
    return x if isinstance(x, dict) else {}


def _get(objects, oid):
    """The object of a map by ID, or None when `oid` is not an ID (a file may give anything)."""
    return objects.get(oid) if isinstance(oid, str) else None


def study_of(doc):
    """The study fields of a claimset (title, exploration, ext, ...): its `study` from claimset v0.47; before, its
    `paper`, which held them with the entry fields."""
    paper = doc.get("paper")
    return paper if isinstance(paper, dict) else _dict(doc.get("study"))


def entry_of(doc):
    """The entry fields of a claimset (id, version, ...): its `entry` from claimset v0.47; before, its `paper`."""
    paper = doc.get("paper")
    return paper if isinstance(paper, dict) else _dict(doc.get("entry"))


#: What a plan records (claimset v0.48 §3.3.3), read on each claim that names it.
PLAN_FIELDS = ("planned_at", "planned_at_anchor", "test", "estimate", "exploration")


def with_plans(doc):
    """The claimset with each claim read with its plan: from claimset v0.48 a plan is written once, in `plans`, and a
    claim names it in `plan`; the plan's time, anchor and test, estimate or exploration are the claim's, as a file of
    an earlier version writes them on the claim (§1). A field the claim writes itself is kept. `doc` is not changed."""
    plans = {p["id"]: p for p in _list(doc.get("plans")) if isinstance(p, dict) and isinstance(p.get("id"), str)}
    if not plans:
        return doc
    claims = []
    for c in _list(doc.get("claims")):
        plan = _get(plans, c.get("plan")) if isinstance(c, dict) else None
        if plan is not None:
            c = dict({k: plan[k] for k in PLAN_FIELDS if k in plan}, **c)
        claims.append(c)
    return dict(doc, claims=claims)


def is_assumption(c):
    kinds = [s.get("kind") for s in _list(c.get("support")) if isinstance(s, dict)]
    return bool(kinds) and all(k == "assumption" for k in kinds)


def _warrant_premises(c, warrants):
    """The premises of the warrants a claim names, as its own `warrant` or on a support entry (claimset §3.5)."""
    ids = [c.get("warrant")] + [s.get("warrant") for s in _list(c.get("support")) if isinstance(s, dict)]
    return [p for w in ids if isinstance(w, str) for p in _list(_dict(warrants.get(w)).get("premises"))
            if isinstance(p, str)]


def _assumptions(c, evidence):
    """The assumptions a claim relies on: its own `assumptions` and, from 0.10, those of the evidence its support names
    (formal evidence lists a theorem's conditions there, claimset §3.4)."""
    out = []
    named = _list(c.get("assumptions")) + [a for s in _list(c.get("support")) if isinstance(s, dict)
                                           for a in _list(_dict(_get(evidence, s.get("evidence"))).get("assumptions"))]
    for a in named:
        if isinstance(a, str) and a not in out:
            out.append(a)
    return out


def _rests_on(c, evidence, warrants):
    """The IDs a claim rests on (§2): its `depends_on` and assumptions, and from 0.10 its evidence's assumptions and
    its warrants' premises. IDs that are not this file's claims (a cited claim, claimset v0.48) are left to the caller."""
    return ([d for d in _list(c.get("depends_on")) if isinstance(d, str)] + _assumptions(c, evidence)
            + _warrant_premises(c, warrants))


def _limitations_of(doc, c):
    """The limitations that affect a claim (§3.5): those whose `affects` names it and, from 0.10, those it lists in its
    own `limitations` (claimset v0.47 and earlier record both directions; v0.48 only `affects`)."""
    own = {x for x in _list(c.get("limitations")) if isinstance(x, str)}
    return [lim for lim in _list(doc.get("limitations")) if isinstance(lim, dict)
            and (c.get("id") in _list(lim.get("affects")) or lim.get("id") in own)]


#: A deviation limitation as lab records exported it before they wrote category `deviation` (§3.2, 0.10).
EXPORTED_DEVIATION = re.compile(r"^\s*Lab run \S+ deviated from plan ")


def _deviation(lim):
    """Whether a limitation records a deviation from a plan (claimset §3.3.3)."""
    return lim.get("category") == "deviation" or (
        lim.get("category") == "analytic_flexibility" and isinstance(lim.get("statement"), str)
        and EXPORTED_DEVIATION.match(lim["statement"]) is not None)


def _from_v060(doc):
    """Whether a file follows claimset v0.60 or later, whose `planning` is `confirmatory` or `exploratory` alone
    (§3.2, 0.15). A file that states no version is read as an earlier one."""
    m = re.fullmatch(r"(\d+)\.(\d+)", str(doc.get("schema_version") or ""))
    return bool(m) and (int(m.group(1)), int(m.group(2))) >= (0, 60)


def _deviated(doc, c):
    """Whether a claim was tested with deviations from its plan (§3.2). A file of claimset v0.51 or earlier says so in
    `planning`. One of v0.60 writes `confirmatory`, and the deviation is a limitation of category `deviation` that
    affects the claim; a planned estimate is not charged, as before (its `planning` was `planned_estimate`)."""
    if c.get("planning") == "confirmatory_with_deviations":
        return True
    return (_from_v060(doc) and c.get("planning") == "confirmatory" and not isinstance(c.get("estimate"), dict)
            and any(lim.get("category") == "deviation" for lim in _limitations_of(doc, c)))


def _scoped(c):
    """Whether a claim states a scope (§3.3): an item in a list of it (claimset v0.60: `conditions`, `excludes`), or a
    value under a key of it (earlier versions). A scope whose lists are all empty states nothing."""
    scope = _dict(c.get("scope"))
    return any(v not in (None, "", [], {}) for v in scope.values())


def _public_record(doc):
    rid = _dict(study_of(doc).get("exploration")).get("lab_record")
    for a in _list(doc.get("artefacts")):
        if isinstance(a, dict) and a.get("id") == rid:
            return _dict(a.get("availability")).get("level") == "public"
    return False


def _cites_observations(s, evidence):
    """Whether a support entry names the observations its claim reports (§3.1): a result entry, a table row, from 0.13
    a table column (claimset v0.51), or data rows, or evidence that records no results or tables."""
    if any(isinstance(r, str) and SPECIFIC.search(r) for r in _list(s.get("results"))):
        return True
    e = _dict(_get(evidence, s.get("evidence")))
    return bool(e) and not _list(e.get("results")) and not _list(e.get("tables"))


ROW_OR_COLUMN = re.compile(r"^([^.#]+)\.(T\d+)(?:\.[rc]\d+)?$")
RESULT = re.compile(r"^([^.#]+)\.(R\d+)$")


def _gives_error(x):
    """Whether a result entry, or evidence giving only an estimate, records its Monte Carlo error (§3.1, 0.13)."""
    return bool(_dict(x).get("interval")) or bool(_dict(x).get("uncertainty"))


def _table_gives_error(table):
    """Whether a table has a column for an interval or an uncertainty (§3.1, 0.13): `field` `interval.*` or
    `uncertainty.*` (claimset v0.51), or before v0.51 the reserved condition key `uncertainty`."""
    for col in _list(_dict(table).get("columns")):
        col = _dict(col)
        field = col.get("field")
        if isinstance(field, str) and field.startswith(("interval.", "uncertainty.")):
            return True
        if "uncertainty" in _dict(col.get("conditions")):
            return True
    return False


def _monte_carlo_error(c, evidence):
    """§3.1 (0.13): whether the claim cites observations of a stochastic simulation (its evidence lists `seeds`, or from
    0.14 gives `randomness: repetitions`) none of which gives its Monte Carlo error. From 0.14 evidence whose random
    numbers only choose test cases (`randomness: test_cases`, claimset v0.51 as amended on 2026-12-20) is not read. False when it cites none the rubric can read: rows of a data artefact, or an
    observation its evidence does not hold."""
    seen = []
    for s in _list(c.get("support")):
        if not isinstance(s, dict) or s.get("kind") != "simulation" or not _cites_observations(s, evidence):
            continue
        e = _dict(_get(evidence, s.get("evidence")))
        randomness = e.get("randomness")                                                     # 0.14
        if randomness == "test_cases" or not (_list(e.get("seeds")) or randomness == "repetitions"):
            continue
        cited = [r for r in _list(s.get("results")) if isinstance(r, str)]
        if not cited:                                                   # the evidence records only an estimate
            seen.append(_gives_error(e))
            continue
        for r in cited:
            m, n = RESULT.match(r), ROW_OR_COLUMN.match(r)
            ev = _dict(_get(evidence, (m or n).group(1))) if (m or n) else {}
            if m:
                obs = [x for x in _list(ev.get("results")) if _dict(x).get("id") == m.group(2)]
                gives = _gives_error(obs[0]) if obs else None
            elif n:
                obs = [x for x in _list(ev.get("tables")) if _dict(x).get("id") == n.group(2)]
                gives = _table_gives_error(obs[0]) if obs else None
            else:
                gives = None
            if gives is None:
                return False
            seen.append(gives)
    return bool(seen) and not any(seen)


def _simulated_only(c):
    """§3.1 (0.13): whether every support entry of the claim that reports observations is `simulation`."""
    kinds = [s.get("kind") for s in _list(c.get("support")) if isinstance(s, dict) and s.get("kind") in OBSERVATION_KINDS]
    return bool(kinds) and all(k == "simulation" for k in kinds)


def _review(x):
    """The `review` extension block of a claimset object, or {} (claimset extension `review`)."""
    return _dict(_dict(_dict(x).get("ext")).get("review"))


def is_cited_claim(target, doc):
    """Whether `target` names a claim published on EntryLib, which the file cites (§3.1, 0.10): a global claim ID, or a
    target the file lists in `cited_claims` (claimset v0.48)."""
    if not isinstance(target, str):
        return False
    listed = [_dict(x).get("target") for x in _list(doc.get("cited_claims"))]
    return target in listed or CLAIM_ID.match(target) is not None


def _cited_target(s, doc):
    """The target and identifier type a `cited` support entry points to, directly or through its reference."""
    ref = next((r for r in _list(doc.get("references")) if isinstance(r, dict) and r.get("id") == s.get("reference")),
               None) if isinstance(s.get("reference"), str) else None
    src = ref if ref is not None else s
    return src.get("target"), src.get("id_type")


def _cited_key(c, s, doc):
    """§3.1 (0.5): the cost key of a `cited` support entry, from how its work was read (the reference's
    `ext.review.read`) and the passages the claim gives for it: on the support entry (`ext.review.extracts`, review
    0.2, claimset v0.49), or, in review 0.1, on the claim, each naming its reference."""
    rid = s.get("reference")
    ref = next((r for r in _list(doc.get("references")) if isinstance(r, dict) and r.get("id") == rid), None)
    if not isinstance(rid, str) or _review(ref).get("read") != "full_text":
        return "cited"
    arts = {a.get("id") for a in _list(doc.get("artefacts")) if isinstance(a, dict)}
    extracts = ([e for e in _list(_review(c).get("extracts")) if isinstance(e, dict) and e.get("reference") == rid]
                + [e for e in _list(_review(s).get("extracts")) if isinstance(e, dict)])          # review 0.2
    if any(_text(e.get("exact")) and isinstance(e.get("artefact"), str) and e["artefact"] in arts for e in extracts):
        return "cited_quoted"
    if any(_text(e.get("text")) or _text(e.get("exact")) for e in extracts):
        return "cited_text"
    return "cited_full_text"


def _text(x):
    return isinstance(x, str) and bool(x.strip())


def _support_cost(c, by_id, evidence, doc, warrants=None):
    """The key and cost of the claim's strongest support (§3.1): (key, cost), or (None, None) when it has none."""
    costs = CHECKS["support_kind"]["costs"]
    best = None
    for s in _list(c.get("support")):
        kind = s.get("kind") if isinstance(s, dict) else None
        if kind == "cited":
            key = "cited_claim" if is_cited_claim(_cited_target(s, doc)[0], doc) else _cited_key(c, s, doc)   # 0.10
        elif kind in OBSERVATION_KINDS:
            key = "evidence" if _cites_observations(s, evidence) else "evidence_unspecified"
        elif kind in EVIDENCE_KINDS:
            key = "evidence"
        elif kind == "formal_proof":
            v = c.get("verification")
            key = ("formal_checked" if v in ("machine_checked", "agent_checked", "peer_checked")
                   else "formal_disputed" if v == "disputed" else "formal_unchecked")
        elif kind == "argument":
            named = [d for d in _list(c.get("depends_on")) + _warrant_premises(c, warrants or {}) if isinstance(d, str)]
            from_claims = any(by_id[d] and not is_assumption(by_id[d]) if d in by_id else is_cited_claim(d, doc)
                              for d in named)                                      # 0.10: a cited claim too
            # 0.10: from claims, an argument is enough only for a recommendation (RUBRIC §3.1)
            # 0.12: a design choice takes the same step from claims to what is done
            key = ("argument_from_claims" if from_claims and c.get("type") in ("methodological", "prescriptive")
                   else "argument")
            if c.get("type") == "interpretive":                 # 0.11: an interpretation costs by its checks
                v = c.get("verification")
                key = ("argument_checked" if v in ("agent_checked", "peer_checked")
                       else "argument_disputed" if v == "disputed" else "argument")
        elif kind in costs:
            key = kind
        else:
            continue
        if best is None or costs[key] < costs[best]:
            best = key
    return best, (costs[best] if best else None)


def _api_model_studied(c, doc, evidence):
    """Whether every API-only model in the evidence the claim's support names is what is studied there (§3.3)."""
    weights = {m.get("id"): m.get("weights") for m in _list(doc.get("models")) if isinstance(m, dict)}
    roles = [_dict(dm).get("role") for s in _list(c.get("support")) if isinstance(s, dict)
             for dm in _list(_dict(_get(evidence, s.get("evidence"))).get("models"))
             if weights.get(_dict(dm).get("model")) == "api_only"]
    return bool(roles) and all(r in STUDIED_ROLES for r in roles)


NAME_WITH_DIGITS = re.compile(r"(?<![\w.])[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*")


def _has_numbers(statement):
    text = MATH.sub(" ", TERM.sub(" ", statement if isinstance(statement, str) else ""))
    text = re.sub(r"\b[A-Z]{1,2}\d+(?:\.[A-Za-z]*\d+)*\b", " ", text)       # object IDs: C4, E1.T1.r2
    text = NAME_WITH_DIGITS.sub(lambda m: " " if re.search(r"[A-Za-z]", m.group(0)) else m.group(0), text)  # GPT-4o
    return re.search(r"\d", text) is not None


#: Planning values of claims planned before they were run (§3.2): tests, and estimates (claimset v0.42).
PLANNED = ("confirmatory", "confirmatory_with_deviations", "planned_estimate")


def no_planning(c):
    """§3.2 (0.11): a claim that rests on something other than a plan, whatever its file's version says: a formal
    claim (its proof), an interpretive claim with no test and no estimate (its argument), or from 0.12 a design choice
    (a `prescriptive` claim, claimset v0.51 as amended on 2026-12-19), whose plan is its search (`review_search`)."""
    t = c.get("type")
    return t in ("formal", "prescriptive") or (
        t == "interpretive" and not _dict(c.get("test")) and not _dict(c.get("estimate")))


def _unplanned_cost(c, public_record):
    """What the claim would cost for being exploratory (§3.2): the most its plan's problems may cost."""
    if no_planning(c):                                                                          # 0.11
        return 0
    record = "with_public_record" if public_record else "without_public_record"
    if c.get("type") in INFERENTIAL:
        return CHECKS["exploratory_inference"]["costs"][record]
    if c.get("role") == "principal" and c.get("type") != "formal":
        return CHECKS["exploratory_principal"]["costs"][record]
    return 0


def _review_search(doc, cid, public_record, choice=False):
    """§3.2 (0.5): a review's plan is its search: what its principal claims cost for the search the claimset records;
    from 0.12 a design choice's too (`choice`)."""
    ch = CHECKS["review_search"]
    review = _review(study_of(doc))
    if not _list(review.get("searches")):
        record = "with_public_record" if public_record else "without_public_record"
        return [("review_search", cid, ch["costs"]["no_search"][record], [cid],
                 {"what": "none is recorded; the choice was made among works the authors knew" if choice else
                  "none is recorded; the claims were confirmed against works the authors knew"})]
    parts, costs = [], []
    if not _dict(review.get("protocol")):
        parts.append("the searches follow no recorded protocol")
        costs.append(ch["costs"]["no_protocol"])
    flags = [f for f in _list(review.get("flags")) if isinstance(f, str)]
    if flags:
        parts.append("flagged " + ", ".join(f.replace("_", " ") for f in flags))
        costs += [ch["cost_each_flag"]] * len(flags)
    if not costs:
        return []
    return [("review_search", cid, sum(repeated(sorted(costs, reverse=True))), [cid], {"what": "; ".join(parts)})]


def _capped(plan, limit):
    """A plan's problems cut so that together they cost at most `limit`, the costliest kept first (§3.2)."""
    out = []
    for check, key, cost, claims, args in sorted(plan, key=lambda i: -i[2]):
        cost = min(cost, limit)
        limit -= cost
        if cost > 0:
            out.append((check, key, cost, claims, args))
    return out


#: Support keys of a claim that has support of its own, so that a cited premise is background to it (§2, 0.5).
OWN_SUPPORT = {"evidence", "evidence_unspecified", "formal_checked", "formal_unchecked", "formal_disputed"}
CITED_KEYS = {"cited", "cited_quoted", "cited_text", "cited_full_text", "cited_claim"}


def _instances(doc, c, by_id, public_record, evidence, warned, warrants=None):
    """The problems of one claim itself: [(check, key, cost, objects, args)]. `warned` is the set of (rule, where) of
    the validator's warnings, or None when they were not given."""
    out = []
    cid = c.get("id")
    formal = c.get("type") == "formal"

    key, cost = _support_cost(c, by_id, evidence, doc, warrants)
    if key is None:
        cost = CHECKS["support_kind"]["costs"]["unstated"]
    if cost:
        out.append(("support_kind", cid, cost, [cid], {"what": SUPPORT_WORDS.get(key or "unstated"),
                                                        "cited": key in CITED_KEYS}))

    if _dict(c.get("test")).get("framework") == "frequentist" and _simulated_only(c):            # 0.13
        out.append(("simulation_test", cid, CHECKS["simulation_test"]["costs"]["frequentist"], [cid], {}))
    if c.get("role") == "principal" and _monte_carlo_error(c, evidence):                         # 0.13
        out.append(("no_monte_carlo_error", cid, CHECKS["no_monte_carlo_error"]["costs"]["missing"], [cid], {}))

    planning = c.get("planning")
    record = "; the lab record shows every run" if public_record else ""
    t = c.get("type")
    a_type = ("An " if t[0] in "aeiou" else "A ") + t if isinstance(t, str) and t else "A"
    designed = planning == "exploratory" and public_record and isinstance(c.get("exploration"), dict)   # 0.9
    withheld_counted = False       # 0.10: an exploratory cost that already counts a lab record that is not public
    if t == "prescriptive":                                                                     # 0.12: its search
        if c.get("role") == "principal":
            limit = CHECKS["exploratory_principal"]["costs"]["with_public_record" if public_record
                                                             else "without_public_record"]
            out += _capped(_review_search(doc, cid, public_record, choice=True), limit)
            withheld_counted = not public_record and not _list(_review(study_of(doc)).get("searches"))
    elif planning in (None, "exploratory") and not designed:
        cost = _unplanned_cost(c, public_record)
        if cost and "review" in _dict(c.get("ext")) and t not in INFERENTIAL:
            out += _capped(_review_search(doc, cid, public_record), cost)
            withheld_counted = not public_record and not _list(_review(study_of(doc)).get("searches"))
        elif cost and planning is None and c.get("role") == "principal":                      # 0.9
            out.append(("planning_unstated", cid, cost, [cid], {"record": record}))
            withheld_counted = not public_record
        elif t in INFERENTIAL:
            out.append(("exploratory_inference", cid, cost, [cid], {"type": a_type, "record": record}))
            withheld_counted = not public_record
        elif cost:
            out.append(("exploratory_principal", cid, cost, [cid], {"type": t or "", "record": record}))
            withheld_counted = not public_record
    plan = []
    if designed:
        cost = CHECKS["exploratory_designed"]["costs"]["inference" if t in INFERENTIAL else "other"]
        if cost:
            plan.append(("exploratory_designed", cid, cost, [cid], {"type": a_type}))
    planned = planning in PLANNED or designed
    if planned:
        anchor = c.get("planned_at_anchor")
        costs = CHECKS["plan_anchor"]["costs"]
        if anchor == "git_remote" or anchor in (None, "none"):
            how = "by a git push only" if anchor == "git_remote" else "by nothing"
            plan.append(("plan_anchor", cid, costs["git_remote" if anchor == "git_remote" else "none"], [cid],
                         {"how": how}))
    if _deviated(doc, c):
        plan.append(("plan_deviations", cid, CHECKS["plan_deviations"]["costs"]["deviations"], [cid], {}))
    flags = [f for f in _list(_dict(c.get("test")).get("flags")) + _list(_dict(c.get("estimate")).get("flags"))
             + _list(_dict(_dict(c.get("ext")).get("qualitative")).get("test_flags"))                   # 0.10
             if isinstance(f, str)]
    if flags:
        ch = CHECKS["plan_flags"]
        plan.append(("plan_flags", cid, sum(repeated([ch["cost_each"]] * len(flags))), [cid],
                     {"flags": ", ".join(f.replace("_", " ") for f in flags)}))

    lim_costs = CHECKS["limitation"]["costs"]
    lims, deviations = [], set()
    for lim in _limitations_of(doc, c):
        if _restated(lim, warned):
            continue
        cost = _dict(lim_costs.get(lim.get("impact"))).get(lim.get("mitigation") or "none", 0)
        if cost:
            lims.append(("limitation", lim.get("id"), cost, [cid],
                         {"id": lim.get("id"), "impact": str(lim.get("impact", "")).replace("_", " "),
                          "mitigation": "not mitigated" if (lim.get("mitigation") or "none") == "none"
                          else f"mitigation {lim.get('mitigation')}", "statement": lim.get("statement", "")}))
            if _deviation(lim):
                deviations.add(lim.get("id"))
    plan, lims = _deviations_once(plan, lims, deviations)
    if planned:                     # 0.10: a planned claim's deviations are problems of its plan, within its cap
        plan += [i for i in lims if i[1] in deviations]
        lims = [i for i in lims if i[1] not in deviations]
    plan = _capped(plan, _unplanned_cost(c, public_record)) if planned else plan
    plan_and_lims = _explained_flags(plan + lims, c, doc)
    out += [i for i in plan_and_lims if i[0] != "limitation"]
    lims = [i for i in plan_and_lims if i[0] == "limitation"]

    level = c.get("verifiability")
    if key in (None, "unstated", "expert_judgement"):        # 0.10: support_kind already counts what sets the level;
        level = None                                         # withheld material counts by its flag (below)
    if level in CHECKS["verifiability"]["costs"]:
        out.append(("verifiability", cid, CHECKS["verifiability"]["costs"][level], [cid],
                    {"level": level.replace("_", " ")}))
    vflags = [f for f in _list(c.get("verifiability_flags"))
              if isinstance(f, str) and f not in ("unstated_support", "unanchored_plan")
              and not (f == "lab_record_withheld" and withheld_counted)                                  # 0.10
              and not (f == "api_model_dependency" and _api_model_studied(c, doc, evidence))
              and not (f == "support_material_withheld" and level in CHECKS["verifiability"]["costs"])]   # 0.10
    if vflags:
        ch = CHECKS["verifiability_flags"]
        out.append(("verifiability_flags", cid, sum(repeated([ch["cost_each"]] * len(vflags))), [cid],
                    {"flags": ", ".join(f.replace("_", " ") for f in vflags)}))

    if not formal and not _scoped(c):
        out.append(("no_scope", cid, CHECKS["no_scope"]["costs"]["missing"], [cid], {}))
    prior = CHECKS["no_prior_work"]["costs"]
    if c.get("role") != "principal":
        pass
    elif not _list(doc.get("references")):          # 0.10: what no_references charged (0.7), whatever the novelty
        out.append(("no_prior_work", cid, prior["no_references"], [cid], {"what": "the claimset cites no work"}))
    elif c.get("novelty") not in ("not_applicable", "synthesis"):                               # 0.6: synthesis
        outside = any(isinstance(r, dict) and r.get("id_type") != "local" for r in _list(c.get("relations")))
        cited = any(isinstance(s, dict) and s.get("kind") == "cited" for s in _list(c.get("support")))
        rests = any(isinstance(d, str) and d not in by_id and is_cited_claim(d, doc)                # 0.10
                    for d in _list(c.get("depends_on")))
        if not (outside or cited or rests):
            out.append(("no_prior_work", cid, prior["unrelated"], [cid],
                        {"what": "it relates to none of the works the claimset cites"}))
    if t == "prescriptive" and c.get("role") == "principal" and not _list(c.get("alternatives")):     # 0.12
        out.append(("no_alternatives", cid, CHECKS["no_alternatives"]["costs"]["missing"], [cid], {}))
    if warned is not None:
        unsourced = not formal and ("W17", f"claims:{cid}.statement") in warned
    else:
        unsourced = not formal and _has_numbers(c.get("statement")) and not any(
            isinstance(s, dict) and _list(s.get("results")) for s in _list(c.get("support")))
    if unsourced:
        out.append(("numbers_without_results", cid, CHECKS["numbers_without_results"]["costs"]["missing"], [cid], {}))

    out += lims
    for aid in _assumptions(c, evidence):
        a = by_id.get(aid)
        if isinstance(a, dict) and a.get("check") == "unchecked":
            out.append(("unchecked_assumption", aid, CHECKS["unchecked_assumption"]["cost_each"], [cid],
                        {"id": aid, "statement": a.get("statement", "")}))
    return out


def _deviations_once(plan, lims, deviations):
    """§3.2 (0.10): a deviation from the plan is charged once: the claim pays the larger of `plan_deviations` and the
    limitations that record its deviations, counted together as repeated problems (§3.6), not both."""
    flagged = [i for i in plan if i[0] == "plan_deviations"]
    recorded = [i for i in lims if i[1] in deviations]
    if not flagged or not recorded:
        return plan, lims
    if sum(repeated([i[2] for i in recorded])) >= flagged[0][2]:
        return [i for i in plan if i[0] != "plan_deviations"], lims
    return plan, [i for i in lims if i[1] not in deviations]


def _explained_flags(out, c, doc):
    """§3.2 (0.8): a limitation that affects the claim and names the plan whose flags it has explains them; the
    claim pays the larger of the flags and that limitation, not both."""
    flags = [i for i in out if i[0] == "plan_flags"]
    plan = _dict(c.get("test")).get("lab_plan") or _dict(c.get("estimate")).get("lab_plan")
    if not flags or not isinstance(plan, str) or not plan:
        return out
    named = re.compile(r"\b" + re.escape(plan.split(".")[0]) + r"(?:\.R\d+)?\b")
    statements = {lim.get("id"): lim.get("statement") for lim in _list(doc.get("limitations")) if isinstance(lim, dict)}
    explaining = [i for i in out if i[0] == "limitation" and isinstance(statements.get(i[1]), str)
                  and named.search(statements[i[1]])]
    if not explaining:
        return out
    lim = max(explaining, key=lambda i: i[2])
    drop = flags[0] if flags[0][2] < lim[2] else lim
    return [i for i in out if i is not drop]


def _restated(lim, warned):
    """A limitation that only restates the declared competing interest (warning 46; §3.5)."""
    return warned is not None and ("W46", f"limitations:{lim.get('id')}.statement") in warned


def _closure(cid, by_id, rests_on):
    """The claim and every claim of the file it rests on (`rests_on`: {claim ID: the IDs it rests on}, §2), followed
    to the end. An ID that names no claim of the file, such as a cited claim (claimset v0.48), is not followed."""
    seen, stack = [], [cid]
    while stack:
        x = stack.pop()
        if x in seen or x not in by_id:
            continue
        seen.append(x)
        stack.extend(rests_on.get(x, []))
    return seen


def repeated(costs):
    """The costs of repeated problems of one check on one claim (RUBRIC.md §3.6): sorted from the largest, the first
    in full and each next one half the one before (rounded down, at least 1), so that every one removed or mitigated
    lowers the total and the total stays below twice the largest."""
    return [0 if c <= 0 else max(1, c // 2 ** i) for i, c in enumerate(sorted(costs, reverse=True))]


def _aggregate(instances):
    """Instances counted as RUBRIC.md §3.6: {(check, key): {cost, claims, objects, args}}; key is None for `kind`."""
    out = {}
    for check, key, cost, claims, args in instances:
        k = (check, None) if CHECKS[check]["count"] == "kind" else (check, key)
        p = out.setdefault(k, {"check": check, "cost": 0, "claims": [], "args": args, "whats": {}})
        if cost > p["cost"]:
            p["cost"], p["args"] = cost, args
        if check == "support_kind":                       # one problem over claims that rest on different support
            p["whats"][args["what"]] = max(cost, p["whats"].get(args["what"], 0))
        for c in claims:
            if c not in p["claims"]:
                p["claims"].append(c)
    for p in out.values():
        whats = p.pop("whats")
        if len(whats) > 1:                                # named, the costliest first (§4.3)
            p["args"] = dict(p["args"], what="; ".join(sorted(whats, key=lambda w: -whats[w])))
    for check in {k[0] for k in out if CHECKS[k[0]]["count"] == "each"}:
        items = sorted((p for k, p in out.items() if k[0] == check), key=lambda p: -p["cost"])
        for p, cost in zip(items, repeated([p["cost"] for p in items])):
            p["cost"] = cost
    return out


def _sort_claims(ids):
    return sorted(ids, key=lambda i: (len(i), i))


def _result(agg):
    total = sum(p["cost"] for p in agg.values())
    value = max(0, 100 - total)
    lost = {g: 0 for g in GROUPS}
    for p in agg.values():
        lost[CHECKS[p["check"]]["group"]] += p["cost"]
    return value, {g: _dot(v) for g, v in lost.items()}


def score(doc, warnings=None, cited=None):
    """The Support scores of a published claimset (RUBRIC.md §2–5), given the validator's warnings for it when
    they are available (its validation report). `cited`, the scores on EntryLib of the published claims the file cites
    ({global claim ID: score}), is accepted as the site supplies it, and from 0.10 changes no cost: a cited claim costs
    the claim citing it nothing (§3.1)."""
    doc = with_plans(doc)
    claims = [c for c in _list(doc.get("claims")) if isinstance(c, dict) and isinstance(c.get("id"), str)]
    by_id = {c["id"]: c for c in claims}
    evidence = {e["id"]: e for e in _list(doc.get("evidence")) if isinstance(e, dict) and isinstance(e.get("id"), str)}
    warned = None if warnings is None else {(_dict(w).get("rule"), _dict(w).get("where")) for w in _list(warnings)}
    warrants = {w["id"]: w for w in _list(doc.get("warrants")) if isinstance(w, dict) and isinstance(w.get("id"), str)}
    rests_on = {c["id"]: _rests_on(c, evidence, warrants) for c in claims}
    public_record = _public_record(doc)
    own = {c["id"]: _instances(doc, c, by_id, public_record, evidence, warned, warrants)
           for c in claims if not is_assumption(c)}
    background = {c["id"] for c in claims if _support_cost(c, by_id, evidence, doc, warrants)[0] in OWN_SUPPORT}
    cap = CHECKS["support_kind"]["background_max"]
    limited = {c["id"] for c in claims if any(not _restated(lim, warned) for lim in _limitations_of(doc, c))}
    for c in claims:                                            # no_limitation (§3.5): nothing it rests on declares one
        if (c["id"] in own and c.get("role") == "principal" and c.get("type") != "formal"
                and not limited & set(_closure(c["id"], by_id, rests_on))):
            own[c["id"]].append(("no_limitation", c["id"], CHECKS["no_limitation"]["costs"]["missing"], [c["id"]], {}))

    def gathered(ids):
        """The problems of these claims and of what they rest on. A claim with support of its own pays for a cited
        premise, background to it, at most what an unchecked assumption costs (§2, 0.5)."""
        out = []
        for x in ids:
            for cid in _closure(x, by_id, rests_on):
                for i in own.get(cid, []):
                    if cid != x and x in background and i[0] == "support_kind" and i[4].get("cited"):
                        i = (i[0], i[1], min(i[2], cap), i[3], i[4])
                    out.append(i)
        return out

    principal = [c["id"] for c in claims if c.get("role") == "principal" and c["id"] in own]
    principal_agg = _aggregate(gathered(principal)) if principal else {}
    everything = _aggregate(gathered(list(own)))
    # Problem IDs: those of the principal claims first, by cost, then the rest; stable for a given file.
    order = sorted(principal_agg, key=lambda k: (-principal_agg[k]["cost"], k[0], str(k[1])))
    order += sorted((k for k in everything if k not in principal_agg), key=lambda k: (k[0], str(k[1])))
    pid = {k: f"P{i + 1}" for i, k in enumerate(order)}

    def describe(k, p):
        ch = CHECKS[k[0]]
        try:
            text = ch["text"].format(**p["args"])
        except (KeyError, IndexError):
            text = ch["text"]
        return {"check": k[0], "group": ch["group"], "cost": p["cost"], "claims": _sort_claims(p["claims"]),
                "arises_in": _sort_claims(p["claims"]),
                "objects": [k[1]] if k[1] is not None else [], "text": text, "fix": ch["fix"]}

    problems = {pid[k]: describe(k, principal_agg.get(k) or everything[k]) for k in order}

    out_claims = {}
    for cid in own:
        agg = _aggregate(gathered([cid]))
        mine = set(_aggregate(own[cid]))
        value, dots = _result(agg)
        listed = sorted(agg, key=lambda k: (-agg[k]["cost"], pid[k]))
        out_claims[cid] = {"score": value, "band": band(value), "dots": dots,
                           "problems": [pid[k] for k in listed if agg[k]["cost"]],
                           "costs": {pid[k]: agg[k]["cost"] for k in listed if agg[k]["cost"]},
                           "inherited": {pid[k]: problems[pid[k]]["arises_in"] for k in listed
                                         if agg[k]["cost"] and k not in mine}}

    # A problem's cost is the most it costs any one claim (a repeated problem may cost one claim less than another);
    # its claims are every claim it lowers, as the claims' own lists say (§2: inherited problems).
    for k in order:
        lowered = [cid for cid, c in out_claims.items() if pid[k] in c["costs"]]
        if lowered:
            problems[pid[k]]["cost"] = max(out_claims[c]["costs"][pid[k]] for c in lowered)
            problems[pid[k]]["claims"] = _sort_claims(lowered)

    whole = None
    if principal:
        # The claimset's score is the mean of its principal claims' (§5), shown with the lowest; its dots, the worst of
        # each group among them.
        lowest = min(principal, key=lambda c: (out_claims[c]["score"], len(c), c))
        value = int(sum(out_claims[c]["score"] for c in principal) / len(principal) + 0.5)
        rank = {"green": 0, "amber": 1, "red": 2}
        dots = {g: max((out_claims[c]["dots"][g] for c in principal), key=rank.get) for g in GROUPS}
        listed = [k for k in order if k in principal_agg and principal_agg[k]["cost"]]
        whole = {"score": value, "band": band(value), "dots": dots, "problems": [pid[k] for k in listed],
                 "principal": principal, "lowest": lowest, "lowest_score": out_claims[lowest]["score"],
                 "lowest_problems": out_claims[lowest]["problems"]}
    return {"rubric": VERSION, "claims": out_claims,
            "assumptions": [c["id"] for c in claims if is_assumption(c)], "claimset": whole, "problems": problems}
