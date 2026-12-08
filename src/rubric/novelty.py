"""Novelty in this version: the authors' label and the close-match check (RUBRIC.md §6).

similarity(a, b) -> 0..1, the overlap of the stems of two claim statements
novelty(claim, matches, concept=None) -> {"label", "check", "matches"}

`matches` are the claims of claimsets published on EntryLib before this one that the site found as candidates, each
{"claim": "entrylib:2026.000014#C3", "statement": "..."}; the site finds candidates (by full-text search), this module
decides which match closely and whether the claim acknowledges them.
"""

import re

CLOSE = 0.6

STOP = set("""
a about above after again against all also an and any are as at be because been before being below between both but by
can could did do does doing down during each either few for from further had has have having here how if in into is it
its itself just less more most much must no nor not of off on once only or other our out over own same shall should so
some such than that the their them then there these they this those through to too under until up upon very was we were
what when where whether which while who whom why will with within without would yet
""".split())

# Endings removed, longest first, when at least three letters remain (RUBRIC.md §6).
ENDINGS = ("ational", "ations", "ation", "ments", "ment", "ings", "ing", "ies", "ied", "ed", "es", "ly", "s")

TERM = re.compile(r"\[\[[^\]:]+:([^\]]*)\]\]")
MATH = re.compile(r"\$\$.+?\$\$|\$[^$]+\$|\\\(.+?\\\)", re.S)
WORD = re.compile(r"[^\W_]+")


def _stem(w):
    for e in ENDINGS:
        if w.endswith(e) and len(w) - len(e) >= 3:
            return w[: -len(e)]
    return w


def stems(statement):
    """The set of stems of a statement: terms as their text, mathematics removed, stop words dropped."""
    text = MATH.sub(" ", TERM.sub(lambda m: m.group(1), statement if isinstance(statement, str) else ""))
    return {_stem(w) for w in WORD.findall(text.lower()) if w not in STOP}


def similarity(a, b):
    """Overlap coefficient of the stems of two statements: shared stems over those of the shorter one."""
    sa, sb = stems(a), stems(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def _concept(global_id):
    """entrylib:2026.000014@v2#C3 -> entrylib:2026.000014"""
    return re.split(r"[@#]", global_id, maxsplit=1)[0] if isinstance(global_id, str) else ""


def _list(x):
    return x if isinstance(x, list) else []


def _unversioned(global_id):
    """entrylib:2026.000014@v2#C3 -> entrylib:2026.000014#C3"""
    return re.sub(r"@v\d+(?=#|$)", "", global_id)


def novelty(claim, matches, concept=None, references=None):
    """The claim's novelty label and the close-match check: check is "none" (no close match on EntryLib),
    "acknowledged" (close matches, all related to, cited by or rested on by the claim) or "unacknowledged"; matches
    lists the close ones, each with its similarity and whether it is acknowledged. Matches from the claim's own
    claimset (`concept`) are ignored. `references` are the file's, for cited support that names a reference (from 0.6).
    From 0.10 a claim its `depends_on` names (a cited claim, claimset v0.48) is acknowledged too, and claims are
    compared with or without their version."""
    label = claim.get("novelty")
    named = [r.get("target") for r in _list(claim.get("relations")) if isinstance(r, dict)]
    refs = {r.get("id"): r.get("target") for r in _list(references) if isinstance(r, dict)
            and isinstance(r.get("id"), str)}
    named += [s.get("target") if s.get("target") else refs.get(s.get("reference"))
              for s in _list(claim.get("support")) if isinstance(s, dict) and s.get("kind") == "cited"
              and isinstance(s.get("reference"), (str, type(None)))]
    named += _list(claim.get("depends_on"))                                                       # 0.10
    targets = {t for t in named if isinstance(t, str)}
    targets |= {_concept(t) for t in targets} | {_unversioned(t) for t in targets}
    close = []
    for m in matches or []:
        gid = m.get("claim") if isinstance(m, dict) else None
        if not isinstance(gid, str) or (concept and _concept(gid) == concept):
            continue
        s = similarity(claim.get("statement"), m.get("statement"))
        if s >= CLOSE:
            close.append({"claim": gid, "similarity": round(s, 2),
                          "acknowledged": bool({gid, _unversioned(gid), _concept(gid)} & targets)})
    close.sort(key=lambda m: -m["similarity"])
    check = ("none" if not close else "acknowledged" if all(m["acknowledged"] for m in close)
             else "unacknowledged")
    return {"label": label if label != "not_applicable" else None, "check": check, "matches": close}


def assess(doc, find=None, warnings=None, cited=None):
    """score(doc) with `novelty`: {claim id: novelty() + `checked`} for every scored claim that has a novelty label.
    Each principal claim is compared with the published claims that find(statement) returns ([{"claim", "statement"}],
    supplied by the caller: the portal's search, or EntryLib's public search); `checked` says whether it was. Without
    `find` nothing is compared and every `checked` is false. `warnings` are the claimset validator's, and `cited` the
    scores of the published claims the file cites, accepted as by score() (from 0.10 they change no cost)."""
    from .score import entry_of, score
    result = score(doc, warnings, cited)
    concept = entry_of(doc).get("id")
    novelty_of = {}
    for c in doc.get("claims") or []:
        if not isinstance(c, dict) or c.get("id") not in result["claims"] or not c.get("novelty"):
            continue
        compared = find is not None and c.get("role") == "principal"
        n = novelty(c, find(c.get("statement")) if compared else [], concept, doc.get("references"))
        n["checked"] = compared
        novelty_of[c["id"]] = n
    result["novelty"] = novelty_of
    return result
