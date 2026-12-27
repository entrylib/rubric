"""The scorer against RUBRIC.md: every check, the counting rules, the claimset rule, novelty."""

import copy
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import rubric  # noqa: E402
from rubric.score import CHECKS  # noqa: E402

REAL = json.loads((ROOT / "tests" / "data" / "entrylib_2026.000001_v3.json").read_text(encoding="utf-8"))


def claim(cid="C1", **extra):
    c = {"id": cid, "statement": "Method M is calibrated on the sample.", "type": "descriptive", "role": "principal",
         "novelty": "extension", "scope": {"data_type": "series"},
         "support": [{"kind": "simulation", "evidence": "E1", "results": ["E1.R1"]}],
         "relations": [{"type": "extends", "target": "10.1000/x", "id_type": "doi"}],
         "planning": "confirmatory", "planned_at_anchor": "platform", "verifiability": "open",
         "verifiability_flags": []}
    c.update(extra)
    return c


def doc(*claims, limitations=None, public_record=False):
    """A claimset of these claims. Unless limitations are given, one addressed limitation affects every claim, so that
    no claim is charged for declaring none (no_limitation)."""
    if limitations is None:
        limitations = [{"id": "L0", "impact": "could_reverse", "mitigation": "addressed",
                        "affects": [c["id"] for c in claims]}]
    d = {"paper": {"exploration": {"lab_record": "A1"}}, "claims": list(claims), "limitations": list(limitations),
         "references": [{"id": "B1", "target": "10.1000/x", "id_type": "doi"}],
         "artefacts": [{"id": "A1", "kind": "lab_record",
                        "availability": {"level": "public" if public_record else "author_only"}}]}
    return d


def problems(result, cid="C1"):
    return {result["problems"][p]["check"]: result["claims"][cid]["costs"][p] for p in result["claims"][cid]["problems"]}


class TestChecks(unittest.TestCase):
    def test_a_clean_claim_scores_100(self):
        r = rubric.score(doc(claim()))
        self.assertEqual((r["claims"]["C1"]["score"], r["claims"]["C1"]["band"]), (100, "high"))
        self.assertEqual(set(r["claims"]["C1"]["dots"].values()), {"green"})
        self.assertEqual(r["rubric"], rubric.VERSION)

    def test_support_kind(self):
        for kind, extra, cost in [("cited", {}, 20), ("argument", {}, 30), ("expert_judgement", {}, 45),
                                  ("unstated", {}, 70), ("consensus", {}, 25),
                                  ("formal_proof", {"type": "formal"}, 25),
                                  ("formal_proof", {"type": "formal", "verification": "peer_checked"}, 0),
                                  ("formal_proof", {"type": "formal", "verification": "disputed"}, 45)]:
            with self.subTest(kind=kind, extra=extra):
                r = rubric.score(doc(claim(support=[{"kind": kind}], **extra)))
                self.assertEqual(problems(r).get("support_kind", 0), cost)
        both = rubric.score(doc(claim(support=[{"kind": "argument"}, {"kind": "simulation", "results": ["E1.R1"]}])))
        self.assertNotIn("support_kind", problems(both))                  # the strongest support counts

    def test_interpretive_argument_costs_by_its_checks(self):
        """§3.1 (0.11): an argument for an interpretive claim costs 10 checked, 30 unchecked, 45 disputed."""
        arg = {"type": "interpretive", "support": [{"kind": "argument"}], "planning": "exploratory"}
        for verification, cost in [("peer_checked", 10), ("agent_checked", 10), ("unchecked", 30), (None, 30),
                                   ("disputed", 45)]:
            with self.subTest(verification=verification):
                extra = dict(arg, verification=verification) if verification else arg
                self.assertEqual(problems(rubric.score(doc(claim(**extra))))["support_kind"], cost)
        # another type argued from nothing pays 30 whatever its checks
        r = rubric.score(doc(claim(type="descriptive", support=[{"kind": "argument"}], verification="peer_checked")))
        self.assertEqual(problems(r)["support_kind"], 30)

    def test_claims_with_no_planning(self):
        """§3.2 (0.11): a formal claim, and an interpretive claim with no test or estimate, pay nothing for their
        planning, whatever their file says of it; an interpretive claim tested under a plan is planned."""
        for t in ("formal", "interpretive"):
            for planning in ("exploratory", None):
                with self.subTest(type=t, planning=planning):
                    p = problems(rubric.score(doc(claim(type=t, planning=planning))))
                    self.assertFalse({"exploratory_principal", "planning_unstated"} & set(p))
        # a formal claim's plan costs nothing: no anchor, deviations or flags
        r = rubric.score(doc(claim(type="formal", planning="confirmatory_with_deviations", planned_at_anchor="none",
                                   test={"framework": "formal", "flags": ["code_changed_after_plan"]})))
        self.assertFalse({"plan_anchor", "plan_deviations", "plan_flags"} & set(problems(r)))
        # an interpretive claim with a test is planned, and its plan's problems cost as any claim's
        r = rubric.score(doc(claim(type="interpretive", planned_at_anchor="none",
                                   test={"framework": "qualitative", "flags": ["coded_before_plan"]})))
        self.assertIn("plan_anchor", problems(r))
        r = rubric.score(doc(claim(type="interpretive", planning="exploratory", test={"framework": "qualitative"})))
        self.assertEqual(problems(r)["exploratory_principal"], 5)

    def choice(self, alternatives=True, searches=None, protocol=None, public_record=False, **extra):
        """A principal design choice (claimset v0.51, type prescriptive), cited work its support."""
        c = claim(type="prescriptive", planning=None, planned_at_anchor=None, test=None,
                  support=[{"kind": "cited", "reference": "B1"}], **extra)
        for k in ("planning", "planned_at_anchor", "test"):
            c.pop(k)
        if alternatives:
            c["alternatives"] = [{"option": "squared error", "reason": "its minimiser is the mean"}]
        d = doc(c, public_record=public_record)
        block = {k: v for k, v in (("searches", searches), ("protocol", protocol)) if v}
        if block:
            d["paper"]["ext"] = {"review": block}
        return problems(rubric.score(d))

    def test_a_choice_pays_for_its_search_not_its_plan(self):
        """§3.2 (0.12): a principal design choice pays review_search, with or without a review block, never
        planning_unstated or exploratory_principal; a plan's problems cost it nothing."""
        p = self.choice()
        self.assertFalse({"planning_unstated", "exploratory_principal", "plan_anchor"} & set(p))
        self.assertEqual(p["review_search"], 5)
        self.assertEqual(self.choice(public_record=True)["review_search"], 3)
        searches = [{"source": "Google Scholar", "query": "loss", "date": "2026-12-01", "results": 40}]
        self.assertEqual(self.choice(searches=searches)["review_search"], 2)                  # no protocol
        self.assertNotIn("review_search", self.choice(searches=searches, protocol={"sources": ["S"],
                                                                                    "include": ["x"]}))
        self.assertNotIn("review_search", self.choice(role="supporting"))                    # principal only
        r = rubric.score(doc(claim(type="prescriptive", planning=None, support=[{"kind": "cited",
                                                                                 "reference": "B1"}],
                                   alternatives=[{"option": "a", "reason": "b"}])))
        pid = next(i for i in r["claims"]["C1"]["problems"] if r["problems"][i]["check"] == "review_search")
        self.assertIn("the choice was made among works the authors knew", r["problems"][pid]["text"])

    def test_no_alternatives(self):
        """§3.4 (0.12): a principal design choice that lists no alternatives costs 3."""
        self.assertEqual(self.choice(alternatives=False)["no_alternatives"], 3)
        self.assertNotIn("no_alternatives", self.choice())
        self.assertNotIn("no_alternatives", self.choice(alternatives=False, role="supporting"))
        self.assertNotIn("no_alternatives", problems(rubric.score(doc(claim(type="methodological")))))

    def test_a_choice_argued_from_claims(self):
        """§3.1 (0.12): an argument from claims costs a design choice 10, as a recommendation; other types 30."""
        premise = claim("C2", role="supporting")
        for t, cost in (("prescriptive", 10), ("methodological", 10), ("descriptive", 30)):
            with self.subTest(type=t):
                c = claim(type=t, support=[{"kind": "argument"}], depends_on=["C2"],
                          alternatives=[{"option": "a", "reason": "b"}])
                self.assertEqual(problems(rubric.score(doc(c, premise)))["support_kind"], cost)

    def test_contested_by_costs_nothing(self):
        """§3.5 (0.12, stated): the works a claim's contested_by lists cost nothing."""
        plain = self.choice()
        contested = self.choice(ext={"review": {"contested_by": [{"reference": "B1", "note": "Argues otherwise."}]}})
        self.assertEqual(plain, contested)

    def test_obtained_data_reused(self):
        """§3.2 (0.11): the flag obtained_data_reused (lab record v0.26) costs as the other test flags."""
        r = rubric.score(doc(claim(test={"flags": ["obtained_data_reused"]})))
        self.assertEqual(problems(r)["plan_flags"], 5)
        self.assertIn("obtained data reused", r["problems"][next(
            p for p in r["claims"]["C1"]["problems"] if r["problems"][p]["check"] == "plan_flags")]["text"])
        self.assertNotIn("plan_flags", problems(rubric.score(doc(claim(test={"flags": []})))))

    def test_exploratory_inference(self):
        r = rubric.score(doc(claim(type="causal", planning="exploratory")))
        self.assertEqual(problems(r)["exploratory_inference"], 15)
        r = rubric.score(doc(claim(type="causal", planning="exploratory"), public_record=True))
        self.assertEqual(problems(r)["exploratory_inference"], 5)
        self.assertIn("A causal claim", r["problems"][r["claims"]["C1"]["problems"][0]]["text"])
        r = rubric.score(doc(claim(type="descriptive", planning="exploratory")))
        self.assertNotIn("exploratory_inference", problems(r))            # a measurement is not a test

    def test_exploratory_principal(self):
        """§3.2 (0.3): an exploratory principal claim of any type pays for being unplanned, less than an inference."""
        for t in ("descriptive", "methodological"):
            self.assertEqual(problems(rubric.score(doc(claim(type=t, planning="exploratory"))))
                             ["exploratory_principal"], 5, t)
        r = rubric.score(doc(claim(type="descriptive", planning="exploratory"), public_record=True))
        self.assertEqual(problems(r)["exploratory_principal"], 3)
        self.assertIn("A principal claim reported without a plan", r["problems"][r["claims"]["C1"]["problems"][0]]["text"])
        mixed = rubric.score(doc(claim("C1", planning="exploratory"),
                                 claim("C2", planning="exploratory", type="methodological")))
        texts = [p["text"] for p in mixed["problems"].values() if p["check"] == "exploratory_principal"]
        self.assertEqual(len(texts), 1)
        self.assertNotIn("descriptive", texts[0])           # one problem for both claims: it names no claim's type
        for quiet in (claim(planning="exploratory", role="supporting"), claim(planning="exploratory", type="formal",
                                                                               support=[{"kind": "formal_proof"}],
                                                                               verification="peer_checked")):
            self.assertNotIn("exploratory_principal", problems(rubric.score(doc(quiet))))

    def test_planning_unstated(self):
        """§3.2 (0.9): a principal claim without planning is shown as such, at the cost it would pay as exploratory."""
        for t, record, cost in (("causal", False, 15), ("causal", True, 5), ("descriptive", False, 5),
                                ("descriptive", True, 3)):
            c = claim(type=t)
            del c["planning"]
            r = rubric.score(doc(c, public_record=record))
            self.assertEqual(problems(r), dict(problems(r), planning_unstated=cost), (t, record))
            self.assertNotIn("exploratory_inference", problems(r))
            self.assertNotIn("exploratory_principal", problems(r))
            stated = rubric.score(doc(claim(type=t, planning="exploratory"), public_record=record))
            self.assertEqual(r["claims"]["C1"]["score"], stated["claims"]["C1"]["score"])   # stating it costs no more
        r = rubric.score(doc(c))
        self.assertIn("does not state how it was planned", r["problems"][r["claims"]["C1"]["problems"][0]]["text"])
        supporting = claim(type="causal", role="supporting")
        del supporting["planning"]
        self.assertNotIn("planning_unstated", problems(rubric.score(doc(supporting))))
        self.assertEqual(problems(rubric.score(doc(supporting)))["exploratory_inference"], 15)

    def test_exploratory_designed(self):
        """§3.2 (0.9): an exploration designed by a plan recorded before its runs, with a public lab record."""
        designed = {"planning": "exploratory", "exploration": {"lab_plan": "PL2"}, "planned_at_anchor": "platform"}
        r = rubric.score(doc(claim(type="causal", **designed), public_record=True))
        self.assertEqual(problems(r), {"exploratory_designed": 2})
        self.assertIn("A causal claim read from a designed exploration", r["problems"]["P1"]["text"])
        r = rubric.score(doc(claim(type="descriptive", **designed), public_record=True))
        self.assertEqual(problems(r), {})
        for t, cost in (("causal", 4), ("descriptive", 2)):              # its plan's anchor counts as a plan's
            r = rubric.score(doc(claim(type=t, **dict(designed, planned_at_anchor="git_remote")), public_record=True))
            self.assertEqual(sum(problems(r).values()), cost, t)
        for t, cost in (("causal", 5), ("descriptive", 3)):              # never more than without the design
            r = rubric.score(doc(claim(type=t, **dict(designed, planned_at_anchor="none")), public_record=True))
            self.assertEqual(sum(problems(r).values()), cost, t)
        r = rubric.score(doc(claim(type="causal", **designed)))           # without a public record it changes nothing
        self.assertEqual(problems(r), {"exploratory_inference": 15})

    def test_a_plan_written_once_in_plans(self):
        """§1 (0.10): claimset v0.48 writes a plan once, in `plans`, and a claim names it in `plan`; it is read as
        the claim's, so each claim scores as it does with the plan written on it."""
        lim = [{"id": "L1", "statement": "Plan PL4's script was written after the data.", "impact": "could_reverse",
                "mitigation": "none", "affects": ["C1"]}]
        cases = [({"type": "causal", "planned_at_anchor": "git_remote",
                   "test": {"lab_plan": "PL4", "flags": ["code_changed_after_plan", "a"]}}, None, False),
                 ({"type": "causal", "planned_at_anchor": "none", "estimate": {"lab_plan": "PL4"}}, lim, False),
                 ({"type": "causal", "test": {"lab_plan": "PL4", "flags": ["a", "b"]}}, lim, False),
                 ({"type": "causal", "planning": "exploratory", "planned_at_anchor": "git_remote",
                   "exploration": {"lab_plan": "PL2"}}, None, True)]
        for fields, lims, public in cases:
            written = rubric.score(doc(claim(**fields), limitations=copy.deepcopy(lims), public_record=public))
            c = claim(**fields)
            plan = {"id": "G1", "planned_at": "2026-12-01T00:00:00Z"}
            for k in ("planned_at_anchor", "test", "estimate", "exploration"):
                if k in c:
                    plan[k] = c.pop(k)
            c["plan"] = "G1"
            d = doc(c, limitations=copy.deepcopy(lims), public_record=public)
            d["plans"] = [plan]
            named = rubric.score(d)
            self.assertEqual(problems(named), problems(written), fields)
            self.assertTrue(problems(named), fields)                     # each case is charged for its plan
            self.assertNotIn("plans", d["claims"][0])                    # the file is not changed
            self.assertNotIn("test", d["claims"][0])
        self.assertEqual(problems(rubric.score(dict(doc(claim(plan="G9")), plans=[]))), {})   # no such plan

    def test_plan(self):
        causal = {"type": "causal"}                                       # unplanned it would cost 15: no cut
        self.assertEqual(problems(rubric.score(doc(claim(planned_at_anchor="git_remote"))))["plan_anchor"], 2)
        self.assertEqual(problems(rubric.score(doc(claim(planned_at_anchor="none", **causal))))["plan_anchor"], 10)
        self.assertEqual(problems(rubric.score(doc(claim(planning="confirmatory_with_deviations", **causal))))
                         ["plan_deviations"], 5)
        r = rubric.score(doc(claim(test={"flags": ["code_changed_after_plan", "a", "b"]}, **causal)))
        self.assertEqual(problems(r)["plan_flags"], 8)                     # repeated: 5 + 2 + 1

    def test_a_limitation_that_explains_flags_is_not_added_to_them(self):
        """§3.2 (0.8): a limitation naming the flagged plan costs the larger of it and the flags, not both."""
        flagged = {"type": "causal", "test": {"lab_plan": "PL4", "flags": ["code_changed_after_plan", "a"]}}

        def cost(statement, impact="could_bias_magnitude", mitigation="none", plan=None):
            c = copy.deepcopy(claim(**flagged))
            if plan:
                c["test"]["lab_plan"] = plan
            lim = {"id": "L1", "statement": statement, "impact": impact, "mitigation": mitigation, "affects": ["C1"]}
            return problems(rubric.score(doc(c, limitations=[lim])))

        alone = problems(rubric.score(doc(claim(**flagged))))
        self.assertEqual(alone["plan_flags"], 7)                                    # 5 + 2
        explained = cost("Plan PL4's script was written after the data were captured.")
        self.assertEqual((explained.get("plan_flags"), explained.get("limitation")), (7, None))   # 6 < 7: flags kept
        worse = cost("Plan PL4's script was written after the data.", impact="could_reverse")
        self.assertEqual((worse.get("plan_flags"), worse.get("limitation")), (None, 10))           # 10 > 7: limitation
        revised = cost("Under PL4 the script changed.", plan="PL4.R2")
        self.assertNotIn("limitation", revised)                                     # PL4 names PL4.R2's plan
        unnamed = cost("The script was written after the data were captured.")
        self.assertEqual((unnamed["plan_flags"], unnamed["limitation"]), (7, 6))   # names no plan: both
        other = cost("Plan PL40 differs.")
        self.assertIn("limitation", other)                                          # PL40 is not PL4

    def test_a_planned_estimate_is_planned(self):
        """§3.2 (0.4): a planned estimate costs nothing for being exploratory; its anchor and flags cost as a test's."""
        est = {"planning": "planned_estimate", "estimate": {"estimands": {"m": {"variable": "MASE"}}, "lab_plan": "PL1"}}
        found = problems(rubric.score(doc(claim(**est))))
        self.assertNotIn("exploratory_principal", found)
        self.assertNotIn("plan_anchor", found)
        unplanned = rubric.score(doc(claim(planning="exploratory")))["claims"]["C1"]["score"]
        self.assertGreater(rubric.score(doc(claim(**est)))["claims"]["C1"]["score"], unplanned)
        flagged = dict(est, planned_at_anchor="git_remote")
        flagged["estimate"] = dict(est["estimate"], flags=["diagnostic_missing"])
        found = problems(rubric.score(doc(claim(type="causal", **flagged))))
        self.assertEqual((found["plan_anchor"], found["plan_flags"]), (2, 5))

    def test_a_plan_never_costs_more_than_no_plan(self):
        """§3.2 (0.3): a plan's problems together cost at most what the same claim would cost unplanned."""
        worst = {"planning": "confirmatory_with_deviations", "planned_at_anchor": "none",
                 "test": {"flags": ["code_changed_after_plan"]}}
        for kind, record in (({}, False), ({}, True), ({"type": "causal"}, False), ({"type": "causal"}, True),
                             ({"role": "supporting"}, False)):
            planned = rubric.score(doc(claim(**kind, **worst), public_record=record))["claims"]["C1"]["score"]
            unplanned = rubric.score(doc(claim(**kind, planning="exploratory"), public_record=record))
            self.assertGreaterEqual(planned, unplanned["claims"]["C1"]["score"], (kind, record))
        r = rubric.score(doc(claim(**worst)))
        self.assertEqual(sum(v for k, v in problems(r).items() if k.startswith("plan_")), 5)   # cut to 5, 10 first
        self.assertEqual(problems(r)["plan_anchor"], 5)

    def test_checkable(self):
        self.assertEqual(problems(rubric.score(doc(claim(verifiability="audit_only"))))["verifiability"], 10)
        self.assertEqual(problems(rubric.score(doc(claim(verifiability="unverifiable"))))["verifiability"], 45)
        r = rubric.score(doc(claim(verifiability_flags=["figure_without_data", "unanchored_plan"])))
        self.assertEqual(problems(r)["verifiability_flags"], 5)            # unanchored_plan counted by plan_anchor
        r = rubric.score(doc(claim(verifiability_flags=["figure_without_data", "unpublished_prompts"])))
        self.assertEqual(problems(r)["verifiability_flags"], 7)

    def test_context(self):
        self.assertEqual(problems(rubric.score(doc(claim(scope={}))))["no_scope"], 10)
        self.assertNotIn("no_scope", problems(rubric.score(doc(claim(scope={}, type="formal",
                                                                         support=[{"kind": "formal_proof"}],
                                                                         verification="peer_checked")))))
        self.assertEqual(problems(rubric.score(doc(claim(relations=[]))))["no_prior_work"], 5)
        self.assertNotIn("no_prior_work", problems(rubric.score(doc(claim(relations=[], novelty="not_applicable")))))
        self.assertNotIn("no_prior_work", problems(rubric.score(doc(claim(relations=[], role="secondary")))))
        self.assertNotIn("no_prior_work", problems(rubric.score(doc(claim(relations=[], novelty="synthesis")))))  # 0.6

    def test_no_prior_work_when_the_claimset_cites_no_work(self):                              # 0.7, 0.10
        """§3.4 (0.10): `no_references` merged into `no_prior_work`: 10 when the claimset cites no work at all."""
        bare = doc(claim(relations=[{"type": "supports", "target": "entrylib:2026.000008@v2#C2",
                                     "id_type": "claimset"}]))
        bare.pop("references")
        self.assertEqual(problems(rubric.score(bare)), {"no_prior_work": 10})    # a claimset's claim is not a citation
        bare["references"] = []
        self.assertEqual(problems(rubric.score(bare)), {"no_prior_work": 10})
        bare["cited_claims"] = [{"target": "entrylib:2026.000008@v2#C2", "name": "n", "statement": "s"}]
        bare["cited_definitions"] = [{"target": "entrylib:2026.000008@v2#D5", "name": "n", "statement": "s"}]
        self.assertEqual(problems(rubric.score(bare)), {"no_prior_work": 10})    # cited claims are not references
        self.assertNotIn("no_prior_work", problems(rubric.score(doc(claim()))))  # the claimset cites a work
        secondary = doc(claim(role="supporting"))
        secondary.pop("references")
        self.assertNotIn("no_prior_work", problems(rubric.score(secondary)))     # only principal claims
        for novelty in ("not_applicable", "synthesis", "extension"):
            nothing = doc(claim(relations=[], novelty=novelty))
            nothing.pop("references")
            self.assertEqual(problems(rubric.score(nothing)), {"no_prior_work": 10}, novelty)   # one cost, not two
        self.assertNotIn("no_references", CHECKS)                                 # retired in 0.10
        text = rubric.score(bare)["problems"]["P1"]["text"]
        self.assertEqual(text, "A principal claim not placed among earlier work: the claimset cites no work")
        text = rubric.score(doc(claim(relations=[])))["problems"]["P1"]["text"]
        self.assertIn("relates to none of the works the claimset cites", text)

    def test_numbers_without_results(self):
        numbers = claim(statement="Coverage is 0.81 on [[D6:M4 sample]].", support=[{"kind": "simulation"}])
        self.assertEqual(problems(rubric.score(doc(numbers)))["numbers_without_results"], 5)
        words = claim(statement="Coverage falls on the [[D6:M4 sample]] in $T_1$ (see E1.T1.r2).",
                      support=[{"kind": "simulation"}])
        self.assertNotIn("numbers_without_results", problems(rubric.score(doc(words))))
        names = claim(statement="Claims scored by claimset-haiku-2 and GPT-4o on M4.", support=[{"kind": "simulation"}])
        self.assertNotIn("numbers_without_results", problems(rubric.score(doc(names))))   # names are not numbers

    def test_numbers_by_the_validators_warning_17(self):
        """§3.4 (0.3): given the validator's warnings, warning 17 on the statement decides; results listed or not."""
        cited = claim(statement="Coverage is 0.81.", support=[{"kind": "simulation", "evidence": "E1",
                                                               "results": ["E1.R1"]}])
        w17 = [{"rule": "W17", "where": "claims:C1.statement", "message": "0.81 ... match no recorded result"}]
        self.assertEqual(problems(rubric.score(doc(cited), warnings=w17))["numbers_without_results"], 5)
        self.assertNotIn("numbers_without_results", problems(rubric.score(doc(cited), warnings=[])))
        bare = claim(statement="Coverage is 0.81.", support=[{"kind": "simulation"}])
        self.assertNotIn("numbers_without_results", problems(rubric.score(doc(bare), warnings=[])))

    def test_open_problems(self):
        lims = [{"id": "L1", "impact": "could_reverse", "mitigation": "none", "affects": ["C1"]},
                {"id": "L2", "impact": "could_bias_magnitude", "mitigation": "partial", "affects": ["C1"]},
                {"id": "L3", "impact": "reduces_precision", "mitigation": "addressed", "affects": ["C1"]},
                {"id": "L4", "impact": "could_reverse", "mitigation": "none", "affects": ["C1"]}]
        r = rubric.score(doc(claim(), limitations=lims))
        self.assertEqual(r["claims"]["C1"]["score"], 84)                   # repeated: 10 + 5 + 1 (3 halved twice)
        a = {"id": "C9", "statement": "Errors are Gaussian.", "type": "descriptive", "role": "supporting",
             "support": [{"kind": "assumption"}], "assumption_category": "statistical", "check": "unchecked"}
        r = rubric.score(doc(claim(assumptions=["C9"]), a))
        self.assertEqual(problems(r)["unchecked_assumption"], 3)
        self.assertEqual(r["assumptions"], ["C9"])
        self.assertNotIn("C9", r["claims"])
        a["check"] = "tested"
        self.assertEqual(rubric.score(doc(claim(assumptions=["C9"]), a))["claims"]["C1"]["score"], 100)

    def test_declaring_a_limitation_never_costs_more_than_declaring_none(self):
        """§3.5 (0.3): no_limitation, and one declared limitation of any impact costs at most as much."""
        silent = rubric.score(doc(claim(), limitations=[]))
        self.assertEqual(problems(silent)["no_limitation"], 10)
        for impact in ("could_reverse", "could_bias_magnitude", "reduces_precision", "reduces_transferability"):
            declared = rubric.score(doc(claim(), limitations=[{"id": "L1", "impact": impact, "mitigation": "none",
                                                                 "affects": ["C1"]}]))
            self.assertNotIn("no_limitation", problems(declared))
            self.assertGreaterEqual(declared["claims"]["C1"]["score"], silent["claims"]["C1"]["score"], impact)
        premise = claim("C2", role="supporting")                       # one on what it rests on is declared too
        r = rubric.score(doc(claim("C1", depends_on=["C2"]), premise,
                             limitations=[{"id": "L1", "impact": "reduces_precision", "mitigation": "none",
                                           "affects": ["C2"]}]))
        self.assertNotIn("no_limitation", problems(r))
        for quiet in (claim(role="supporting"), claim(type="formal", support=[{"kind": "formal_proof"}],
                                                      verification="peer_checked")):
            self.assertNotIn("no_limitation", problems(rubric.score(doc(quiet, limitations=[]))))

    def test_a_restated_competing_interest_costs_nothing(self):
        """§3.5 (0.3): a limitation with the validator's warning 46 is not charged, nor does it count as declared."""
        lims = [{"id": "L1", "impact": "could_bias_magnitude", "mitigation": "none", "affects": ["C1"]}]
        w46 = [{"rule": "W46", "where": "limitations:L1.statement", "message": "restates the competing interest"}]
        self.assertEqual(problems(rubric.score(doc(claim(), limitations=lims)))["limitation"], 6)
        r = rubric.score(doc(claim(), limitations=lims), warnings=w46)
        self.assertNotIn("limitation", problems(r))
        self.assertEqual(problems(r)["no_limitation"], 10)

    def test_evidence_names_the_observations(self):
        """§3.1 (0.3): naming evidence without its observations costs 10; a result, a row or data rows cost nothing."""
        ev = {"id": "E1", "results": [{"id": "R1"}], "tables": [{"id": "T1"}]}
        for results, cost in ((None, 10), (["E1.T1"], 10), (["E1.R1"], 0), (["E1.T1.r2"], 0), (["E1.T1.c3"], 0), (["A4#row=12"], 0)):
            s = {"kind": "empirical_quant", "evidence": "E1", **({"results": results} if results else {})}
            d = doc(claim(support=[s]))
            d["evidence"] = [ev]
            self.assertEqual(problems(rubric.score(d)).get("support_kind", 0), cost, results)
        d = doc(claim(support=[{"kind": "simulation", "evidence": "E2"}]))
        d["evidence"] = [{"id": "E2", "estimate": 0.4}]                    # nothing but an estimate: specific
        self.assertNotIn("support_kind", problems(rubric.score(d)))
        qual = doc(claim(support=[{"kind": "empirical_qual", "evidence": "E1"}]))
        self.assertNotIn("support_kind", problems(rubric.score(qual)))

    def test_simulation_test(self):
        """§3.1 (0.13): a significance test of a claim that reports only simulated observations costs 5."""
        sim = {"kind": "simulation", "evidence": "E1", "results": ["E1.R1"]}
        real = {"kind": "empirical_quant", "evidence": "E2", "results": ["E2.R1"]}
        for framework, support, cost in (("frequentist", [sim], 5), ("deterministic", [sim], 0),
                                          ("equivalence", [sim], 0), ("frequentist", [sim, real], 0),
                                          ("frequentist", [real], 0),
                                          ("frequentist", [sim, {"kind": "cited", "reference": "B1"}], 5)):
            with self.subTest(framework=framework, support=[s["kind"] for s in support]):
                c = claim(support=support, test={"framework": framework})
                self.assertEqual(problems(rubric.score(doc(c))).get("simulation_test", 0), cost)
        planned = doc(claim(plan="G1"))                         # a test written once, in plans (claimset v0.48)
        planned["plans"] = [{"id": "G1", "test": {"framework": "frequentist"}}]
        self.assertEqual(problems(rubric.score(planned))["simulation_test"], 5)
        self.assertEqual(CHECKS["simulation_test"]["group"], "support")

    def test_no_monte_carlo_error(self):
        """§3.1 (0.13): a principal claim citing results of a stochastic simulation, none with its Monte Carlo error,
        costs 3."""
        def cost(results, evidence, role="principal"):
            s = {"kind": "simulation", "evidence": "E1", **({"results": results} if results is not None else {})}
            d = doc(claim(support=[s], role=role))
            d["evidence"] = [dict({"id": "E1", "seeds": [2026]}, **evidence)]
            return problems(rubric.score(d)).get("no_monte_carlo_error", 0)

        bare = {"results": [{"id": "R1", "value": 0.1}], "tables": [{"id": "T1", "columns": ["D1"]}]}
        self.assertEqual(cost(["E1.R1"], bare), 3)
        self.assertEqual(cost(["E1.T1.r2"], bare), 3)
        self.assertEqual(cost(["E1.T1.c1"], bare), 3)                  # columns (claimset v0.51)
        self.assertEqual(cost(None, {"estimate": 0.4}), 3)              # only an estimate
        self.assertEqual(cost(["E1.R1"], bare, role="secondary"), 0)
        self.assertEqual(cost(["E1.R1"], dict(bare, seeds=[])), 0)      # no seeds: a deterministic model
        self.assertEqual(cost(["E1.R1"], dict(bare, randomness="test_cases")), 0)          # 0.14: test cases only
        self.assertEqual(cost(["E1.R1"], dict(bare, randomness="repetitions")), 3)
        self.assertEqual(cost(["E1.R1"], dict(bare, seeds=[], randomness="repetitions")), 3)  # seeds not recorded
        self.assertEqual(cost(["A4#row=12"], bare), 0)                  # rows of a data artefact: not read
        self.assertEqual(cost(["E1.R9"], bare), 0)                      # an observation the evidence does not hold
        self.assertEqual(cost(None, bare), 0)                           # charged by support_kind instead
        with_se = {"results": [{"id": "R1", "value": 0.1, "uncertainty": [{"kind": "se", "value": 0.01}]}]}
        self.assertEqual(cost(["E1.R1"], with_se), 0)
        with_interval = {"results": [{"id": "R1", "value": 0.1, "interval": {"lower": 0.08, "upper": 0.12}}]}
        self.assertEqual(cost(["E1.R1"], with_interval), 0)
        self.assertEqual(cost(None, {"estimate": 0.4, "uncertainty": [{"kind": "se", "value": 0.01}]}), 0)
        se_column = {"tables": [{"id": "T1", "columns": ["D1", {"variable": "D1", "field": "uncertainty.se"}]}]}
        self.assertEqual(cost(["E1.T1.r1"], se_column), 0)
        old_column = {"tables": [{"id": "T1", "columns": ["D1", {"variable": "D1",
                                                                 "conditions": {"uncertainty": "se"}}]}]}
        self.assertEqual(cost(["E1.T1"], old_column), 0)                # before claimset v0.51
        self.assertEqual(cost(["E1.R1", "E1.T1.r1"], dict(bare, tables=se_column["tables"])), 0)   # one gives it
        self.assertEqual(CHECKS["no_monte_carlo_error"]["group"], "support")

    def test_an_argument_from_scored_claims(self):
        """§3.1 (0.3): an argument from claims the file scores costs 10; from nothing, or assumptions only, 30. From
        0.10 the 10 is for a recommendation (a methodological claim) only."""
        arg = {"support": [{"kind": "argument"}], "type": "methodological"}
        premise = claim("C2", role="supporting")
        assumption = {"id": "C3", "statement": "x", "type": "descriptive", "support": [{"kind": "assumption"}]}
        self.assertEqual(problems(rubric.score(doc(claim("C1", depends_on=["C2"], **arg), premise)))["support_kind"],
                         10)
        self.assertEqual(problems(rubric.score(doc(claim("C1", **arg))))["support_kind"], 30)
        self.assertEqual(problems(rubric.score(doc(claim("C1", depends_on=["C3"], **arg), assumption)))
                         ["support_kind"], 30)

    def test_an_argument_is_enough_only_for_a_recommendation(self):
        """§3.1 (0.10): an argument from claims costs 10 for a methodological claim; for any other type, 30."""
        premise = claim("C2", role="supporting")
        for type_, cost in (("methodological", 10), ("interpretive", 30), ("formal", 30), ("descriptive", 30),
                            ("causal", 30), (None, 30)):
            c = claim("C1", depends_on=["C2"], support=[{"kind": "argument"}])
            if type_ is None:
                del c["type"]
            else:
                c["type"] = type_
            self.assertEqual(problems(rubric.score(doc(c, premise)))["support_kind"], cost, type_)
        both = claim("C1", type="interpretive", depends_on=["C2"],
                     support=[{"kind": "argument"}, {"kind": "simulation", "evidence": "E1", "results": ["E1.R1"]}])
        self.assertNotIn("support_kind", problems(rubric.score(doc(both, premise))))   # evidence: the argument adds none

    def test_a_studied_api_model_is_not_a_dependency(self):
        """§3.3 (0.3): api_model_dependency costs nothing when the API-only model is the subject or a baseline."""
        def scored(role):
            d = doc(claim(support=[{"kind": "empirical_quant", "evidence": "E1", "results": ["E1.R1"]}],
                          verifiability_flags=["api_model_dependency"]))
            d["models"] = [{"id": "M1", "weights": "api_only"}, {"id": "M2", "weights": "open"}]
            d["evidence"] = [{"id": "E1", "results": [{"id": "R1"}],
                              "models": [{"model": "M1", "role": role}, {"model": "M2", "role": "instrument"}]}]
            return problems(rubric.score(d)).get("verifiability_flags", 0)
        self.assertEqual((scored("subject"), scored("baseline")), (0, 0))
        self.assertEqual((scored("instrument"), scored("annotator"), scored(None)), (5, 5, 5))

    def test_every_check_is_in_the_rubric_document(self):
        text = (ROOT / "RUBRIC.md").read_text(encoding="utf-8")
        for name in CHECKS:
            self.assertIn(f"`{name}`", text, name)
        self.assertIn(f"v{rubric.VERSION}", text.splitlines()[0])
        self.assertRegex(text, rf"\*\*{re.escape(rubric.VERSION)}\*\*")


class TestOnceAndEverywhere(unittest.TestCase):
    """0.10: each cause charged once (§3.2, §3.3), and each link read wherever the file records it (§2, §3.5)."""

    def test_the_level_is_not_counted_for_support_already_charged(self):
        """§3.3: `unverifiable` is not added to the cost of `unstated` or `expert_judgement` support."""
        for kind, cost in (("unstated", 70), ("expert_judgement", 45)):
            r = rubric.score(doc(claim(support=[{"kind": kind}], verifiability="unverifiable")))
            self.assertEqual(problems(r), {"support_kind": cost}, kind)
        both = claim(support=[{"kind": "expert_judgement"}, {"kind": "unstated"}], verifiability="unverifiable")
        self.assertEqual(problems(rubric.score(doc(both))), {"support_kind": 45})
        found = problems(rubric.score(doc(claim(verifiability="unverifiable"))))      # evidence that is unavailable
        self.assertEqual(found["verifiability"], 45)

    def test_withheld_material_counts_once(self):
        """§3.3 (0.10): `support_material_withheld` counts beside an expert judgement, whose level is not counted, and
        not beside a level that already counts the material."""
        flag = {"verifiability_flags": ["support_material_withheld"]}
        judged = claim(support=[{"kind": "expert_judgement"}], verifiability="unverifiable", **flag)
        self.assertEqual(problems(rubric.score(doc(judged))), {"support_kind": 45, "verifiability_flags": 5})
        judged["verifiability_flags"] = []
        self.assertEqual(problems(rubric.score(doc(judged))), {"support_kind": 45})
        for level, cost in (("unverifiable", 45), ("audit_only", 10)):
            r = rubric.score(doc(claim(verifiability=level, **flag)))              # evidence: the level counts it
            self.assertEqual(problems(r), {"verifiability": cost}, level)

    def test_a_withheld_lab_record_is_charged_once(self):
        """§3.3: `lab_record_withheld` is not counted when the exploratory cost already counts the withheld record."""
        flag = {"verifiability_flags": ["lab_record_withheld"]}
        r = rubric.score(doc(claim(type="causal", planning="exploratory", **flag)))
        self.assertEqual(problems(r), {"exploratory_inference": 15})
        r = rubric.score(doc(claim(planning="exploratory", **flag)))
        self.assertEqual(problems(r), {"exploratory_principal": 5})
        unstated = claim(**flag)
        del unstated["planning"]
        self.assertEqual(problems(rubric.score(doc(unstated))), {"planning_unstated": 5})
        confirmed = rubric.score(doc(claim(type="causal", hypothesis={"lab_event": "PL2"}, **flag)))
        self.assertEqual(problems(confirmed), {"verifiability_flags": 5})               # nothing else counts it

    def deviation(self, statement="The second run used a later data cut.", category="deviation",
                  impact="could_bias_magnitude", mitigation="none"):
        return {"id": "L1", "category": category, "statement": statement, "impact": impact, "mitigation": mitigation,
                "affects": ["C1"]}

    def test_a_deviation_is_charged_once(self):
        """§3.2: a claim pays the larger of `plan_deviations` and the limitations recording its deviations."""
        deviating = {"type": "causal", "planning": "confirmatory_with_deviations"}
        self.assertEqual(problems(rubric.score(doc(claim(**deviating), limitations=[self.deviation()]))),
                         {"limitation": 6})                                                # was 5 + 6
        exported = self.deviation("Lab run RN4 deviated from plan PL2.R1: the data cut changed. Reason: an outage.",
                                  category="analytic_flexibility")
        self.assertEqual(problems(rubric.score(doc(claim(**deviating), limitations=[exported]))), {"limitation": 6})
        partial = self.deviation(mitigation="partial")                                    # 3 < 5: plan_deviations
        self.assertEqual(problems(rubric.score(doc(claim(**deviating), limitations=[partial]))),
                         {"plan_deviations": 5})
        other = self.deviation("Thresholds were chosen after a look at the data.", category="analytic_flexibility")
        self.assertEqual(problems(rubric.score(doc(claim(**deviating), limitations=[other]))),
                         {"plan_deviations": 5, "limitation": 6})                          # not a deviation: both

    def test_a_file_of_v060_says_a_deviation_by_its_limitation(self):
        """§3.2, 0.15: claimset v0.60 writes `confirmatory` for a test with deviations; the limitation of category
        `deviation` that affects the claim says so. A planned estimate is not charged, and an earlier file is read
        by its `planning` alone."""
        tested = {"type": "causal", "planning": "confirmatory", "test": {"framework": "deterministic"}}
        partial = self.deviation(mitigation="partial")
        v060 = dict(doc(claim(**tested), limitations=[partial]), schema_version="0.60")
        self.assertEqual(problems(rubric.score(v060)), {"plan_deviations": 5})
        self.assertEqual(problems(rubric.score(dict(v060, schema_version="0.51"))), {"limitation": 3})   # as it was
        none = dict(doc(claim(**tested)), schema_version="0.60")
        self.assertNotIn("plan_deviations", problems(rubric.score(none)))
        estimated = {"type": "descriptive", "planning": "confirmatory", "estimate": {"estimands": {}}}
        est = dict(doc(claim(**estimated), limitations=[partial]), schema_version="0.60")
        self.assertNotIn("plan_deviations", problems(rubric.score(est)))

    def test_a_scope_of_empty_lists_is_no_scope(self):
        """§3.3, 0.15: claimset v0.60 writes a scope as two lists; with nothing in either, it states no scope."""
        self.assertEqual(problems(rubric.score(doc(claim(scope={"conditions": [], "excludes": []}))))["no_scope"], 10)
        self.assertNotIn("no_scope", problems(rubric.score(doc(claim(scope={"conditions": ["weekly data"]})))))
        self.assertNotIn("no_scope", problems(rubric.score(doc(claim(scope={"excludes": ["D4"]})))))

    def test_a_deviation_is_within_the_cap_of_its_plan(self):
        """§3.2: a planned claim's deviations count with its plan, at most what the claim would cost unplanned."""
        lim = self.deviation(impact="could_reverse")
        r = rubric.score(doc(claim(planning="confirmatory_with_deviations"), limitations=[lim]))
        self.assertEqual(problems(r), {"limitation": 5})                                  # 10, cut to 5
        r = rubric.score(doc(claim(planning="confirmatory", planned_at_anchor="none"), limitations=[lim]))
        self.assertEqual(sum(problems(r).values()), 5)
        unplanned = rubric.score(doc(claim(planning="exploratory"), limitations=[lim]))
        self.assertGreaterEqual(rubric.score(doc(claim(planning="confirmatory_with_deviations"), limitations=[lim]))
                                ["claims"]["C1"]["score"], unplanned["claims"]["C1"]["score"])
        plain = self.deviation(category="measurement", impact="could_reverse")             # not a deviation: no cut
        self.assertEqual(problems(rubric.score(doc(claim(), limitations=[plain]))), {"limitation": 10})

    def test_a_limitation_the_claim_lists_affects_it(self):
        """§3.5: a limitation counts whether `affects` names the claim or the claim lists it in `limitations`."""
        lim = {"id": "L1", "impact": "could_bias_magnitude", "mitigation": "none", "affects": ["C2"]}
        r = rubric.score(doc(claim(limitations=["L1"]), claim("C2", role="secondary"), limitations=[lim]))
        self.assertEqual(problems(r), {"limitation": 6})
        r = rubric.score(doc(claim(), claim("C2", role="secondary"), limitations=[lim]))
        self.assertEqual(problems(r), {"no_limitation": 10})

    def test_the_assumptions_of_formal_evidence(self):
        """§3.5, §2: the assumptions of the evidence a claim's support names are the claim's too."""
        a = {"id": "C9", "statement": "Let f be continuous.", "type": "formal", "role": "supporting",
             "support": [{"kind": "assumption"}], "assumption_category": "theorem_condition", "check": "unchecked"}
        thm = claim(type="formal", support=[{"kind": "formal_proof", "evidence": "E1"}], verification="peer_checked")
        d = doc(thm, a)
        d["evidence"] = [{"id": "E1", "profile": "formal", "foundation": "ZFC", "assumptions": ["C9"]}]
        self.assertEqual(problems(rubric.score(d)), {"unchecked_assumption": 3})
        d["claims"][1]["check"] = "untestable"
        self.assertEqual(problems(rubric.score(d)), {})

    def test_the_premises_of_a_warrant(self):
        """§2, §3.1: a warrant's premises are followed as `depends_on` is."""
        arg = claim(type="methodological", support=[{"kind": "argument", "warrant": "W1"}])
        premise = claim("C2", role="supporting", scope={})
        d = doc(arg, premise)
        d["warrants"] = [{"id": "W1", "reasoning": "deductive", "premises": ["C2"], "text": "C2, hence C1."}]
        r = rubric.score(d)
        self.assertEqual(problems(r), {"support_kind": 10, "no_scope": 10})               # argument from C2, C2's scope
        self.assertEqual(list(r["claims"]["C1"]["inherited"].values()), [["C2"]])
        d["warrants"][0]["premises"] = []
        self.assertEqual(problems(rubric.score(d)), {"support_kind": 30})
        by_claim = doc(claim(type="methodological", warrant="W1", support=[{"kind": "argument"}]), premise)
        by_claim["warrants"] = [{"id": "W1", "reasoning": "deductive", "premises": ["C2"], "text": "C2, hence C1."}]
        self.assertEqual(problems(rubric.score(by_claim))["support_kind"], 10)            # the claim's own warrant

    def test_the_flags_of_the_qualitative_extension(self):
        """§3.2: `ext.qualitative.test_flags` cost as `test.flags` do."""
        coded = claim(type="causal", test={"flags": ["code_changed_after_plan"]},
                      ext={"qualitative": {"test_flags": ["coded_before_plan", "codebook_changed_after_plan"]}})
        self.assertEqual(problems(rubric.score(doc(coded))), {"plan_flags": 8})            # 5 + 2 + 1
        alone = claim(type="causal", test={}, ext={"qualitative": {"test_flags": ["coded_before_plan"]}})
        self.assertEqual(problems(rubric.score(doc(alone))), {"plan_flags": 5})
        self.assertEqual(problems(rubric.score(doc(claim(ext={"qualitative": {"counts": {}}})))), {})


class TestReview(unittest.TestCase):
    """§3.1 and §3.2 (0.5): reviews, from the claimset extension `review`."""

    def review(self, read="full_text", extract=None, searches=None, protocol=None, flags=None, **extra):
        c = claim(support=[{"kind": "cited", "reference": "B1", "locator": "Section 5"}], planning="exploratory",
                  type="methodological", **extra)
        c["ext"] = {"review": {"kind": "summary"}}
        if extract is not None:
            c["ext"]["review"]["extracts"] = [dict({"reference": "B1"}, **extract)]
        d = doc(c)
        d["references"] = [{"id": "B1", "target": "10.1198/jasa.2011.r10138", "id_type": "doi"}]
        if read:
            d["references"][0]["ext"] = {"review": {"read": read}}
        d["artefacts"].append({"id": "A2", "kind": "data", "reference": "B1"})
        block = {k: v for k, v in (("searches", searches), ("protocol", protocol), ("flags", flags)) if v}
        if block:
            d["paper"]["ext"] = {"review": block}
        return problems(rubric.score(d))

    def test_cited_by_how_the_work_was_read(self):
        quoted = {"exact": "the squared error scoring function is consistent for the mean", "artefact": "A2"}
        for read, extract, cost in [("full_text", quoted, 0), ("full_text", {"text": "squared error is consistent"}, 5),
                                    ("full_text", None, 15), ("abstract", quoted, 20), ("secondary", None, 20),
                                    (None, quoted, 20),
                                    ("full_text", {"exact": "words", "artefact": "A9"}, 5)]:   # no such artefact
            with self.subTest(read=read, extract=extract):
                self.assertEqual(self.review(read, extract).get("support_kind", 0), cost)

    def test_saying_how_a_work_was_read_never_costs_more(self):
        unsaid = self.review(None)["support_kind"]
        for read in ("full_text", "abstract", "secondary"):
            self.assertLessEqual(self.review(read).get("support_kind", 0), unsaid, read)

    def test_extracts_on_the_support_entry(self):
        """Review 0.2 (claimset v0.49): an extract is on the `cited` support entry it belongs to, which names its work
        and locator; it counts as the same extract on the claim did in 0.1."""
        quoted = {"exact": "the squared error scoring function is consistent for the mean", "artefact": "A2"}
        for extract, cost in ((quoted, 0), ({"text": "squared error is consistent"}, 5), (None, 15)):
            c = claim(support=[{"kind": "cited", "reference": "B1", "locator": "Section 5"}], planning="exploratory",
                      type="methodological", ext={"review": {"kind": "summary"}})
            if extract:
                c["support"][0]["ext"] = {"review": {"extracts": [extract]}}
            d = doc(c)
            d["references"] = [{"id": "B1", "target": "10.1198/jasa.2011.r10138", "id_type": "doi",
                                "ext": {"review": {"read": "full_text"}}}]
            d["artefacts"].append({"id": "A2", "kind": "data", "reference": "B1"})
            with self.subTest(extract=extract):
                self.assertEqual(problems(rubric.score(d)).get("support_kind", 0), cost)

    def test_an_extract_for_another_work_does_not_count(self):
        self.assertEqual(self.review("full_text", {"reference": "B2", "exact": "x", "artefact": "A2"})["support_kind"], 15)

    def test_review_search(self):
        search = [{"source": "Google Scholar", "query": "consistent scoring", "date": "2026-11-13", "results": 12}]
        protocol = {"sources": ["Google Scholar"], "include": ["methodological papers"]}
        found = self.review()
        self.assertEqual(found["review_search"], 5)
        self.assertNotIn("exploratory_principal", found)                  # instead of it, never on top
        self.assertEqual(self.review(searches=search)["review_search"], 2)
        self.assertNotIn("review_search", self.review(searches=search, protocol=protocol))
        flagged = self.review(searches=search, protocol=protocol,
                              flags=["searched_before_protocol", "protocol_changed_after_search"])
        self.assertEqual(flagged["review_search"], 3)                     # repeated: 2 + 1
        self.assertEqual(self.review(searches=search, flags=["searched_before_protocol", "protocol_changed_after_search"])
                         ["review_search"], 4)                            # no protocol and two flags: 2 + 1 + 1
        self.assertLessEqual(self.review(searches=search, flags=["a", "b", "c", "d"])["review_search"], 5)

    def test_a_support_problem_names_each_kind(self):
        """§4.3 (0.5): one support problem over claims with different support names each kind, the costliest first."""
        r = rubric.score(doc(claim("C1", support=[{"kind": "cited"}]), claim("C2", support=[{"kind": "argument"}])))
        text = next(p["text"] for p in r["problems"].values() if p["check"] == "support_kind")
        self.assertEqual(text, "Rests on argument only; cited work only")
        self.assertEqual((r["claims"]["C1"]["score"], r["claims"]["C2"]["score"]), (80, 70))   # scores unchanged

    def test_without_the_extension_nothing_changes(self):
        c = claim(support=[{"kind": "cited", "reference": "B1"}], planning="exploratory", type="methodological")
        found = problems(rubric.score(doc(c)))
        self.assertEqual((found["support_kind"], found["exploratory_principal"]), (20, 5))
        self.assertNotIn("review_search", found)


ENTRY_FIELDS = ("id", "version", "previous_version", "changes", "answers", "correction_reason", "based_on", "status",
                "status_notice", "date")


def as_v047(d):
    """The same claimset in the shape of claimset v0.47: its `paper` object split into `study` and `entry`."""
    d = copy.deepcopy(d)
    paper = d.pop("paper")
    d["schema_version"] = "0.47"
    d["entry"] = {k: v for k, v in paper.items() if k in ENTRY_FIELDS}
    d["study"] = {("lab_study" if k == "study" else k): v for k, v in paper.items() if k not in ENTRY_FIELDS}
    return d


class TestClaimsetShapes(unittest.TestCase):
    """Files of claimset v0.47 keep in `study` and `entry` what earlier files keep in `paper`; they score the same."""

    def test_a_published_file_scores_the_same_in_either_shape(self):
        self.assertIn("paper", REAL)
        self.assertEqual(rubric.score(as_v047(REAL)), rubric.score(REAL))

    def test_the_lab_record_is_read_from_the_study(self):
        c = claim(planning="exploratory", type="causal")
        for public in (True, False):
            with self.subTest(public=public):
                d = doc(c, public_record=public)
                self.assertEqual(problems(rubric.score(as_v047(d))), problems(rubric.score(d)))
        self.assertEqual(problems(rubric.score(as_v047(doc(c, public_record=True))))["exploratory_inference"], 5)

    def test_the_review_search_is_read_from_the_study(self):
        c = claim(support=[{"kind": "cited", "reference": "B1"}], planning="exploratory", type="methodological")
        c["ext"] = {"review": {"kind": "summary"}}
        d = as_v047(doc(c))
        self.assertEqual(problems(rubric.score(d))["review_search"], 5)
        d["study"]["ext"] = {"review": {"searches": [{"source": "Google Scholar", "query": "q", "results": 3}],
                                        "protocol": {"sources": ["Google Scholar"]}}}
        self.assertNotIn("review_search", problems(rubric.score(d)))

    def test_its_own_entry_is_not_a_close_match(self):
        d = as_v047(REAL)
        principal = next(c for c in d["claims"] if c.get("role") == "principal" and c.get("novelty"))
        own = [{"claim": f"{d['entry']['id']}#C9", "statement": principal["statement"]}]
        self.assertEqual(rubric.assess(d, lambda s: own)["novelty"][principal["id"]]["matches"], [])

    def test_a_file_of_claimset_v048(self):
        """§1 (0.10): v0.48 adds cited claims and definitions; the platform writes role, planning, verification and the
        novelty labels into the published file. A field a file lacks is read as before, and nothing breaks."""
        d = as_v047(REAL)
        d["schema_version"] = "0.48"
        d["cited_claims"] = [{"target": "entrylib:2026.000013@v6#C4", "name": "n", "statement": "s"}]
        d["cited_definitions"] = [{"target": "entrylib:2026.000013@v6#D5", "name": "n", "statement": "s"}]
        self.assertEqual(rubric.score(d), rubric.score(as_v047(REAL)))        # cited lists alone change nothing
        bare = copy.deepcopy(d)
        for c in bare["claims"]:
            for field in ("role", "planning", "verification", "novelty"):
                c.pop(field, None)
        r = rubric.assess(bare, lambda s: [])
        self.assertIsNone(r["claimset"])                                       # no claim is principal
        self.assertEqual(set(r["claims"]), set(rubric.score(d)["claims"]))

    def test_the_whole_claimset_is_scored_under_claimset(self):
        r = rubric.score(as_v047(REAL))
        self.assertNotIn("paper", r)
        self.assertEqual(r["claimset"]["principal"][0][0], "C")
        self.assertTrue(rubric.report(r).startswith("CLAIMSET: Support "))


class TestBackground(unittest.TestCase):
    """§2 and §3.1 (0.5): stating the earlier work a finding rests on never costs more than leaving it out, beyond what
    an unchecked assumption costs; a cited claim published on EntryLib costs nothing (0.10)."""

    def premise(self, **extra):
        return claim("C2", role="supporting", support=[{"kind": "cited", "reference": "B1"}], **extra)

    def test_a_cited_premise_costs_a_claim_with_evidence_at_most_3(self):
        alone = rubric.score(doc(claim()))["claims"]["C1"]["score"]
        r = rubric.score(doc(claim(depends_on=["C2"]), self.premise()))
        self.assertEqual(r["claims"]["C1"]["score"], alone - 3)
        self.assertEqual(r["claims"]["C2"]["score"], 80)                      # the premise keeps its own score

    def test_a_quoted_premise_costs_nothing(self):
        d = doc(claim(depends_on=["C2"]), self.premise())
        d["claims"][1]["ext"] = {"review": {"extracts": [{"reference": "B1", "exact": "w", "artefact": "A2"}]}}
        d["references"] = [{"id": "B1", "target": "10.1/x", "id_type": "doi", "ext": {"review": {"read": "full_text"}}}]
        d["artefacts"].append({"id": "A2", "kind": "data"})
        self.assertEqual(rubric.score(d)["claims"]["C1"]["score"], 100)

    def test_an_argument_from_cited_premises_pays_in_full(self):
        rec = claim(type="methodological", depends_on=["C2"], support=[{"kind": "argument", "warrant": "W1"}])
        self.assertEqual(problems(rubric.score(doc(rec, self.premise())))["support_kind"], 20)   # a review's recommendation

    def test_other_premises_are_not_capped(self):
        weak = claim("C2", role="supporting", support=[{"kind": "expert_judgement"}])
        self.assertEqual(problems(rubric.score(doc(claim(depends_on=["C2"]), weak)))["support_kind"], 45)

    def test_a_cited_claim_costs_nothing(self):
        """§3.1 (0.10): a claim published on EntryLib that the claim cites is scored in its own entry, not here."""
        target = "entrylib:2026.000014@v2#C3"
        c = claim(support=[{"kind": "cited", "target": target, "id_type": "claimset"}])
        self.assertEqual(problems(rubric.score(doc(c))), {})
        for supplied in (92, 40, 100):                           # the site's scores are accepted and change nothing
            self.assertEqual(rubric.score(doc(c), cited={target: supplied}), rubric.score(doc(c)))
        self.assertEqual(problems(rubric.assess(doc(c), cited={target: 40})), {})
        via_ref = doc(claim(support=[{"kind": "cited", "reference": "B1"}]))
        via_ref["references"] = [{"id": "B1", "target": target, "id_type": "claimset"}]
        self.assertEqual(problems(rubric.score(via_ref)), {})
        listed = doc(claim(support=[{"kind": "cited", "target": "cs:C4"}]))   # any target cited_claims lists
        listed["cited_claims"] = [{"target": "cs:C4", "name": "n", "statement": "s"}]
        self.assertEqual(problems(rubric.score(listed)), {})
        work = doc(claim(support=[{"kind": "cited", "target": "entrylib:2026.000014@v2", "id_type": "claimset"}]))
        self.assertEqual(problems(rubric.score(work))["support_kind"], 20)   # a whole entry is cited work

    def test_a_dependency_on_a_cited_claim(self):
        """§2, §3.1, §3.4 (0.10): a `depends_on` naming a cited claim is not unresolved and passes on no problems."""
        target = "entrylib:2026.000013@v6#C4"
        d = doc(claim(depends_on=[target], relations=[]))
        d["cited_claims"] = [{"target": target, "name": "Coverage falls", "statement": "Coverage falls with level."}]
        r = rubric.score(d)
        self.assertEqual(problems(r), {})                                # related to earlier work: no no_prior_work
        self.assertEqual(r["claims"]["C1"]["inherited"], {})
        self.assertEqual(set(r["claims"]), {"C1"})                       # the cited claim is not scored here
        arg = doc(claim(type="methodological", depends_on=[target], support=[{"kind": "argument"}]))
        self.assertEqual(problems(rubric.score(arg))["support_kind"], 10)   # an argument from a published claim
        d["claims"][0]["relations"] = []
        d["claims"][0]["depends_on"] = []
        self.assertEqual(problems(rubric.score(d)), {"no_prior_work": 5})


class TestCounting(unittest.TestCase):
    def test_repeated_problems(self):
        from rubric.score import repeated
        self.assertEqual(repeated([20, 20]), [20, 10])
        self.assertEqual(repeated([10, 20]), [20, 5])
        self.assertEqual(repeated([3, 3, 3, 3]), [3, 1, 1, 1])
        self.assertEqual(repeated([2, 0]), [2, 0])

        def two(mitigation):
            lims = [{"id": "L1", "impact": "could_reverse", "mitigation": "none", "affects": ["C1"]},
                    {"id": "L2", "impact": "could_reverse", "mitigation": mitigation, "affects": ["C1"]}]
            return rubric.score(doc(claim(), limitations=lims))["claims"]["C1"]["score"]
        self.assertEqual([two("none"), two("partial"), two("addressed")], [85, 88, 90])   # every step counts
        self.assertGreater(two("partial"), two("none"))

    def test_a_problem_states_the_most_it_costs_a_claim(self):
        lims = [{"id": "L1", "impact": "could_reverse", "mitigation": "none", "affects": ["C1", "C2"]},
                {"id": "L2", "impact": "could_reverse", "mitigation": "none", "affects": ["C1"]},
                {"id": "L3", "impact": "could_reverse", "mitigation": "none", "affects": ["C1"]}]
        r = rubric.score(doc(claim("C1"), claim("C2"), limitations=lims))
        for p in r["problems"].values():
            charged = [c["costs"][pid] for c in r["claims"].values() for pid in c["costs"]
                       if r["problems"][pid] is p]
            self.assertEqual(p["cost"], max(charged))
        l1 = next(pid for pid, p in r["problems"].items() if p["objects"] == ["L1"])
        self.assertEqual(r["problems"][l1]["cost"], 10)


    def test_a_claim_pays_for_what_it_rests_on_once(self):
        premise = claim("C2", role="supporting", scope={})
        r = rubric.score(doc(claim("C1", scope={}, depends_on=["C2"]), premise))
        self.assertEqual(r["claims"]["C1"]["score"], 90)                   # one no_scope, not two
        self.assertEqual(r["claims"]["C2"]["score"], 90)
        cyclic = rubric.score(doc(claim("C1", depends_on=["C2"]), claim("C2", depends_on=["C1"], scope={})))
        self.assertEqual(cyclic["claims"]["C1"]["score"], 90)

    def test_inherited_problems_are_reported_with_the_claim_they_arise_in(self):
        """§2, §4.3 (0.3): a problem lists every claim it lowers; a claim names what it inherits and from where."""
        r = rubric.score(doc(claim("C1", depends_on=["C2"]), claim("C2", role="supporting", scope={})))
        pid = next(p for p, x in r["problems"].items() if x["check"] == "no_scope")
        self.assertEqual((r["problems"][pid]["claims"], r["problems"][pid]["arises_in"]), (["C1", "C2"], ["C2"]))
        self.assertEqual(r["claims"]["C1"]["inherited"], {pid: ["C2"]})
        self.assertEqual(r["claims"]["C2"]["inherited"], {})
        for p, x in r["problems"].items():                                # the two lists agree
            self.assertEqual(x["claims"], sorted(c for c, item in r["claims"].items() if p in item["costs"]))

    def test_dots(self):
        r = rubric.score(doc(claim(planned_at_anchor="none", scope={}, verifiability="unverifiable")))
        self.assertEqual(r["claims"]["C1"]["dots"],
                         {"support": "green", "plan": "amber", "checkable": "red", "context": "amber", "open": "green"})

    def test_claimset_is_the_mean_of_its_principal_claims(self):
        r = rubric.score(doc(claim("C1", scope={}), claim("C2", scope={}, relations=[]),
                             claim("C3", role="secondary", support=[{"kind": "unstated"}])))
        self.assertEqual(r["claimset"]["score"], 88)                          # (90 + 85) / 2, rounded half up
        self.assertEqual((r["claimset"]["lowest"], r["claimset"]["lowest_score"]), ("C2", 85))
        checks = [r["problems"][p]["check"] for p in r["claimset"]["problems"]]
        self.assertEqual(sorted(checks), ["no_prior_work", "no_scope"])  # a secondary claim is not the claimset's
        no_scope = next(p for p in r["claimset"]["problems"] if r["problems"][p]["check"] == "no_scope")
        self.assertEqual(r["problems"][no_scope]["claims"], ["C1", "C2"])
        self.assertIsNone(rubric.score(doc(claim(role="secondary")))["claimset"])

    def test_the_published_entry(self):
        r = rubric.score(REAL)
        self.assertEqual(r["claimset"]["principal"], ["C1", "C2", "C3", "C4", "C5", "C6"])
        lowest = r["claimset"]["lowest"]
        scores = [r["claims"][c]["score"] for c in r["claimset"]["principal"]]
        self.assertEqual(r["claimset"]["score"], int(sum(scores) / len(scores) + 0.5))
        self.assertEqual(r["claims"][lowest]["score"], min(scores))
        self.assertEqual(r["claimset"]["lowest_score"], min(scores))
        for c in r["claims"].values():
            self.assertEqual(c["score"], 100 - sum(c["costs"].values()))

    def test_odd_files_do_not_break_it(self):
        for d in ({}, {"claims": None}, {"claims": [None, 3, {"id": 4}, {"id": "C1", "support": "x"}]},
                  {"claims": [claim(limitations="x", assumptions=[None], depends_on="C2", scope=[], relations=None,
                                    test="x", verifiability_flags=None)], "limitations": [None, {"affects": None}]},
                  {"claims": [claim(depends_on=[{"x": 1}, ["C2"], None], limitations=[{"x": 1}], warrant=["W1"],
                                    ext={"qualitative": {"test_flags": "x"}}, verifiability="unverifiable",
                                    support=[{"kind": "expert_judgement", "artefacts": [{"x": 1}], "evidence": ["E1"],
                                              "warrant": {"x": 1}}, {"kind": "cited", "target": ["x"]},
                                             {"kind": "argument", "warrant": "W1"}])],
                   "cited_claims": [None, {"target": ["x"]}, "entrylib:2026.000001#C1"],
                   "warrants": [None, {"id": "W1", "premises": "C2"}], "evidence": [{"id": "E1", "assumptions": "x"}],
                   "limitations": [{"id": "L1", "category": "deviation", "statement": None, "affects": "C1"}],
                   "artefacts": [{"id": "A1", "underlying_data": ["A1"]}], "references": None}):
            rubric.assess(d, lambda s: [])


class TestNovelty(unittest.TestCase):
    def test_similarity(self):
        a = "On the [[D6:M4 sample]], the 80% coverage of AutoMSARIMA falls with the level ratio."
        b = "The coverage of AutoMSARIMA falls with the level ratio on M4 samples."
        self.assertGreaterEqual(rubric.similarity(a, b), 0.6)
        self.assertLess(rubric.similarity(a, "Exponential smoothing has an admissible region."), 0.3)
        self.assertEqual(rubric.similarity("", b), 0.0)

    def test_close_match(self):
        c = claim(statement="The coverage of AutoMSARIMA falls with the level ratio on the M4 sample.",
                  relations=[{"type": "extends", "target": "entrylib:2026.000014@v1#C3", "id_type": "claimset"}])
        same = "AutoMSARIMA coverage falls with the level ratio on M4."
        r = rubric.novelty(c, [{"claim": "entrylib:2026.000014#C3", "statement": same}], "entrylib:2026.000020")
        self.assertEqual((r["label"], r["check"]), ("extension", "acknowledged"))
        r = rubric.novelty(c, [{"claim": "entrylib:2026.000015#C1", "statement": same}], "entrylib:2026.000020")
        self.assertEqual(r["check"], "unacknowledged")
        self.assertEqual(r["matches"][0]["claim"], "entrylib:2026.000015#C1")
        r = rubric.novelty(c, [{"claim": "entrylib:2026.000020#C1", "statement": same},
                               {"claim": "entrylib:2026.000016#C1", "statement": "Something else entirely."}],
                           "entrylib:2026.000020")
        self.assertEqual((r["check"], r["matches"]), ("none", []))
        self.assertIsNone(rubric.novelty(claim(novelty="not_applicable"), [])["label"])

    def test_a_synthesis_acknowledges_what_it_cites(self):
        """§6 (0.6): a claim citing a published claim acknowledges a close match with it."""
        same = "AutoMSARIMA coverage falls with the level ratio on M4."
        c = claim(statement="The coverage of AutoMSARIMA falls with the level ratio on the M4 sample.",
                  novelty="synthesis", relations=[], support=[{"kind": "cited", "reference": "B1"}])
        refs = [{"id": "B1", "target": "entrylib:2026.000014@v1#C3", "id_type": "claimset"}]
        match = [{"claim": "entrylib:2026.000014#C3", "statement": same}]
        r = rubric.novelty(c, match, "entrylib:2026.000020", refs)
        self.assertEqual((r["label"], r["check"]), ("synthesis", "acknowledged"))
        self.assertEqual(rubric.novelty(c, match, "entrylib:2026.000020")["check"], "unacknowledged")   # no refs
        c["support"] = [{"kind": "cited", "target": "entrylib:2026.000014@v1#C3", "id_type": "claimset"}]
        self.assertEqual(rubric.novelty(c, match, "entrylib:2026.000020")["check"], "acknowledged")
        d = doc(c)
        d["references"] = refs
        self.assertEqual(rubric.assess(d, lambda s: match)["novelty"]["C1"]["check"], "acknowledged")

    def test_a_claim_acknowledges_the_cited_claims_it_rests_on(self):
        """§6 (0.10): a close match with a claim its `depends_on` names is acknowledged, with or without version."""
        same = "AutoMSARIMA coverage falls with the level ratio on M4."
        c = claim(statement="The coverage of AutoMSARIMA falls with the level ratio on the M4 sample.", relations=[])
        for named, matched in (("entrylib:2026.000014@v2#C3", "entrylib:2026.000014#C3"),
                               ("entrylib:2026.000014@v2#C3", "entrylib:2026.000014@v2#C3"),
                               ("entrylib:2026.000014#C3", "entrylib:2026.000014@v3#C3")):
            c["depends_on"] = [named]
            r = rubric.novelty(c, [{"claim": matched, "statement": same}], "entrylib:2026.000020")
            self.assertEqual(r["check"], "acknowledged", (named, matched))
        c["depends_on"] = ["C2"]
        r = rubric.novelty(c, [{"claim": "entrylib:2026.000014#C3", "statement": same}], "entrylib:2026.000020")
        self.assertEqual(r["check"], "unacknowledged")


if __name__ == "__main__":
    unittest.main()
