# EntryLib scoring rubric, v0.15

How EntryLib scores the claimsets it publishes. This document is normative: the scorer (`src/rubric/`) implements it, and the costs in `src/rubric/rubric.json` are the ones stated here. Every score records the rubric version it was computed under.

## 1. What is scored

Two things, kept apart:

- **Support**, the main score: how far the claimset's own record supports each claim. A number from 0 to 100 for every claim that is not an assumption, and one for the claimset as a whole.
- **Novelty**, secondary: what a claim adds to earlier work. In this version a label, not a number (§6).

A claim's Support and its novelty do not affect each other. A careful replication can be well supported and not new.

The score is written **Support**, with a capital. In code type, `support` is the claimset's own field for what a claim rests on (claimset §3.3), which the checks read. Until 0.6.1 this document called the score *reliability*; the scores and their rules are the same.

Field paths are written as in claimset v0.47, whose `study` object holds what a file says of its study (`study.exploration`, `study.ext`) and whose `entry` object its identity once published (`entry.id`); in files of claimset v0.46 and earlier, the same fields are in the `paper` object, and the rubric reads them there. Claimset v0.48 adds `cited_claims` and `cited_definitions`: the claims and definitions of entries published on EntryLib that the claimset uses, each named by its versioned identifier (`target`, such as `entrylib:2026.000013@v6#C4`) with its name and statement copied from the published entry. They are not the claimset's own claims (§3.1). In v0.48 authors no longer write a claim's `role`, `planning`, `verification` or the novelty labels `refutation`, `replication` and `extension`: the platform derives them and writes them into the published file, as it does `verifiability`, and the rubric reads them there. A field a file lacks is read as before (§3.1, §3.2). In v0.48 a plan is written once, in the top-level `plans`, and each claim planned under it names it in `plan`: the rubric reads the plan's `planned_at_anchor`, its test's or estimate's `flags` and `lab_plan`, and its `exploration`, as the claim's, where earlier files write them on the claim (§3.2).

In this version every score is computed by rules from the published claimset file and, where given, the warnings of the claimset validator published with it (its validation report): warning 17 (§3.4) and warning 46 (§3.5). From 0.5 to 0.9 the scores on EntryLib of the published claims the file cites, which the site supplies, changed what citing them cost; from 0.10 the site may still supply them, and they change no cost (§3.1). The rules check the record, not the science: whether a claim follows from its evidence, whether its scope is narrower than the data, and what the authors did not declare are left to a reviewer (planned: issue #1). The page says so, and scores may change as the rubric and reviews develop.

## 2. Support of a claim

A claim starts at 100. Each **problem** found by the checks below costs points. The claim's score is 100 minus the costs of its problems and of the problems of every claim it rests on, followed to the end, with each problem counted once. A claim rests on the claims its `depends_on` and `assumptions` name and, from 0.10, on the assumptions of the evidence its support names (formal evidence lists a theorem's conditions in its `assumptions`, claimset §3.4) and on the `premises` of its warrants (the warrant a claim or its `argument` support names, claimset §3.5). A `depends_on` entry or premise that names a cited claim (claimset v0.48 `cited_claims`) names a claim of another entry, which this rubric does not score: it is not unresolved, and it passes on no problems (from 0.10). The score is never below 0. A problem a claim has from what it rests on is **inherited**: it lowers the claim like its own, and is reported with the claim it arises in (§4.3).

**Background** (from 0.5). A claim with support of its own (evidence or a proof, §3.1) often rests on earlier work too: an ARIMA study on the conditions under which ARIMA forecasts are optimal, a measurement on its instrument's calibration. Stating such a premise, as a claim with `cited` support that the claim's `depends_on` names, tells a reader what the finding needs; leaving it out hides it. So a claim with support of its own pays for the `cited` support of what it rests on at most what an unchecked assumption costs (3, `unchecked_assumption`), and nothing when the premise quotes its passage from a work read in full or cites a claim published on EntryLib (§3.1). The premise keeps its own score. A claim whose own support is an argument from such premises, as a review's recommendation is, pays for them in full: they are what it rests on, not its background.

Assumption claims (whose only support kind is `assumption`, claimset §3.8) are not scored. They are taken as given; an unchecked assumption costs the claims that rest on it (check `unchecked_assumption`).

Every problem names its check, the objects it concerns and what would remove it. Nothing else lowers a score.

**Kinds of work.** The rubric has no switch for the kind of work a claimset declares. Each check reads what a claim's own record holds: an experiment's claims cite results, a proof's claim its proof, a review's claims the works they summarise. A kind of work whose record the core format cannot hold records it in an extension of the claimset format (claimset §2.7), and the checks read that extension's fields where a claim has them (§3.1, §3.2: the `review` extension). Declaring an extension without its record changes nothing: such a claim costs what the core alone would.

## 3. The checks

Each check belongs to one of five **groups**. A claim shows one dot per group (§4.2).

| Group | What it covers |
|---|---|
| Evidence | what the claim rests on |
| Plan | whether the test was planned before it was run, and how the plan was anchored |
| Checkable | whether a reader can obtain what is needed to check the claim |
| Context | where the claim holds, what earlier work it relates to, and which recorded results its numbers come from |
| Open problems | limitations and assumptions that are still open |

### 3.1 Evidence

The group is named `support` in `rubric.json` and in the scores, after the claimset field it reads; it is shown as **Evidence**, because Support is the score's own name.

`support_kind`: the cost of the claim's strongest support (the cheapest of its support entries):

| Support | Cost |
|---|---|
| evidence: `empirical_qual`, `demonstration`; `empirical_quant`, `empirical_obs`, `simulation` citing the observations the claim reports (below) | 0 |
| `empirical_quant`, `empirical_obs`, `simulation` naming the evidence without the observations the claim reports | 10 |
| `formal_proof`, with `verification` `machine_checked`, `agent_checked` or `peer_checked` | 0 |
| `formal_proof`, `unchecked` (or no verification) | 25 |
| `formal_proof`, `disputed` | 45 |
| `cited`, the work read in full and the passage the claim rests on quoted from a captured copy (`review` extension, below) | 0 |
| `cited`, the work read in full and the passage given as text, without a captured copy | 5 |
| `cited`, the work read in full, no passage given | 15 |
| `cited`, a claim published on EntryLib (below) | 0 |
| `cited` | 20 |
| `consensus` | 25 |
| `argument` from claims, for a `methodological` claim, or from 0.12 a `prescriptive` one (from 0.10; the claim's `depends_on`, or from 0.10 the `premises` of its warrants, name a claim of the file that is not an assumption, or a cited claim published on EntryLib) | 10 |
| `argument` for an `interpretive` claim (from 0.11), by its `verification`: `peer_checked` or `agent_checked` | 10 |
| `argument` for an `interpretive` claim, `disputed` (from 0.11) | 45 |
| `argument`: from nothing, or for a claim of any other type, or for an `interpretive` claim `unchecked` (or with no verification) | 30 |
| `expert_judgement` | 45 |
| `unstated` | 70 |

An `empirical_quant`, `empirical_obs` or `simulation` support entry **cites the observations** the claim reports when its `results` name a result entry (`E1.R3`), a table row (`E1.T1.r2`), from 0.13 a table column (`E1.T1.c3`, claimset v0.51: the claim rests on every row of the column, or on the cells where the rows and columns it cites cross), or rows of a data artefact (`A4#row=12`), or when the evidence records no results or tables (only an `estimate`). Naming the evidence alone, or a whole table (`E1.T1`), is a pointer that does not say which numbers the claim rests on. Whether the cited observations show what the claim says is a reviewer's question (issue #1), not a rule's.

**Cited work in a review** (from 0.5). A review's claims rest on the works it cites; that is its method, not a gap in its record. What a reader needs to check such a claim is the passage it rests on, from a work the authors read. The `review` extension records both (claimset extension `review`, §1.1–1.2): on a reference, `ext.review.read`, how far the work was read; the passages its `cited` support rests on (from review 0.2 on the `cited` support entry, `ext.review.extracts`, which names the reference; in review 0.1 on the claim, each extract naming the reference), quoted verbatim (`exact`) from the artefact holding the copy that was read, or given as `text` where no copy was captured. A `cited` support entry costs:

- 0 when its reference was read in full (`read: full_text`) and an extract of the claim for that reference is quoted (`exact`) from an artefact of the file: the claimset records the observation the claim rests on, as evidence citing its results does. Whether the passage says what the claim says is a reviewer's question (issue #1), not a rule's.
- 5 when the work was read in full and the extract gives the passage as `text` only: a reader finds it in the work, not in the file.
- 15 when the work was read in full and no extract is given: the authors' account that they read it, without the passage.
- 20 otherwise: a work read in its abstract (`abstract`) or through others' accounts (`secondary`), or one whose reading is not said. Saying how a work was read never costs more than not saying it.

**A cited claim published on EntryLib** (from 0.5; costs nothing from 0.10). A claim of an entry published on EntryLib is named by its global ID (`entrylib:2026.000014@v2#C3`): from a `cited` support entry, directly or through its reference (`id_type: claimset` in files before claimset v0.48); in claimset v0.48, listed in `cited_claims`, from a claim's `depends_on` too. A cited claim is not one of this claimset's claims: it has its own Support score in its own entry, and is not scored again here. Naming it costs the citing claim nothing: a `cited` support entry naming it costs 0, and a `depends_on` entry naming it passes on no problems (§2). From 0.5 to 0.9 such an entry cost 100 minus the claim's score on EntryLib, at most 20, from the scores the site supplied; the scorer still accepts them (`score(doc, cited=…)`), and from 0.10 they change no cost.

An argument from claims costs less than an argument alone: the premises' problems reach the claim anyway (§2), so it is not charged twice for them, and a cited claim's problems are counted in its own entry.

**What an argument is enough for** (from 0.10). A recommendation (a `methodological` claim: what to use, how to evaluate, which method to prefer) goes from findings to what to do, a step that weighs the findings and cannot be measured or proved; guideline methods such as GRADE rate it apart from the certainty of the evidence. An argument from claims is its normal support, and costs 10, for the step from the premises to the recommendation. A design choice (a `prescriptive` claim, claimset v0.51 as amended on 2026-12-19: which loss, which estimator, which test a study uses, chosen over others) takes the same step, from what the works, claims and proofs it rests on establish to what is done, and from 0.12 its argument from claims costs 10 too. A claim of any other type says what is true (of data, of a model, of a population) or what explains it: an argument is then a gap, and costs 30, as an argument from nothing does. A derivation is a proof (`formal_proof`, 0 when checked, §3.1); an explanation of a result is a hypothesis until a test or evidence supports it (0 when evidence cites its observations). The rubric reads the claim's `type` as the authors give it; a page shows it beside the claim, and whether it is the right type is a reviewer's question (issue #1). From 0.3 to 0.9 an argument from claims cost 10 whatever the claim's type.

**An interpretation** (from 0.11). An `interpretive` claim argued in the claimset (support `argument`) is an interpretation of the study's evidence: it explains or reads the evidence, and claims to test nothing. What a reader can rely on is whether someone who did not write it went through the argument and confirmed it: a second coder, a peer debriefing, a person or an agent who is not an `author` (claimset §5, *Checks*). Claimset v0.50 summarises its checks as `verification`, as it does a proof's. An argument for an interpretive claim then costs 10 when it is checked (`peer_checked` or `agent_checked`): a check does not make an interpretation certain as it does a proof, so it still costs what an argument from claims costs a recommendation. Unchecked, or in a file that gives no verification (claimset v0.49 and earlier), it costs 30, as before; disputed, 45, as a disputed proof.

**Simulated output** (from 0.13). A stochastic simulation, one that draws random numbers (its evidence lists `seeds`, or from 0.14 gives `randomness: repetitions`), estimates what its model would give over endless repetitions. Each estimate has a Monte Carlo error that only more repetitions reduce: fixed seeds make it reproducible, not exact (claimset v0.38 to v0.51, erratum of 2026-12-20). EntryLib's planning guide for simulation studies gives the argument and its references (https://github.com/entrylib/study-planning/blob/main/simulation/analysis.md#no-tests). Two checks of the Evidence group follow from it:

- `simulation_test`: a claim tested by a null-hypothesis significance test (`test.framework: frequentist`) whose support reports only simulated observations (every `empirical_quant`, `empirical_obs` and `simulation` support entry is `simulation`, and there is at least one) costs 5. The study chooses its number of repetitions, so the p-value of a difference between methods on simulated output falls as repetitions are added, whatever the size of the difference: a large study finds every difference significant, a small one none, and the verdict says how much was run, not whether the difference matters. Compare by the difference and its Monte Carlo error against the smallest difference that matters, fixed in advance (`deterministic` or `equivalence`). A claim that also reports real observations (an `empirical_quant` or `empirical_obs` support entry, as when a model's output is compared with data from the system it models) may test them, and is not charged. Cost 5, as a significance test is the claim's verdict, and the verdict rests on a number the study sets.
- `no_monte_carlo_error`: a principal claim whose `simulation` support cites the observations it reports (above) from stochastic evidence costs 3 when none of them gives its Monte Carlo error: no result entry it cites gives an `interval` or an `uncertainty`; no table it cites, by its rows, its columns or whole, has a column for an interval or an uncertainty (`field` `interval.lower`, `interval.upper` or `uncertainty.<kind>`, claimset v0.51; before v0.51, a column whose conditions give the reserved key `uncertainty`); and evidence that records only an estimate gives neither. Without the error a reader cannot tell a difference between methods from the noise of the simulation. Rows of a data artefact (`A4#row=12`), which the rubric does not read, are not charged, nor evidence named without its observations, which `support_kind` charges. From 0.14 a simulation that draws random numbers only to choose test cases is not charged either: its evidence gives `randomness: test_cases` (claimset v0.51 as amended on 2026-12-20), its random numbers only pick the cases a deterministic computation is run or checked on (whether a check accepts a model, whether two implementations agree), and its results describe those cases, as counts or the largest value found, and estimate no average, so they have no Monte Carlo error to give. Whether the evidence is described rightly is a reviewer's question (issue #1). Cost 3: the estimates are there and only their precision is missing, as small a gap as an unchecked assumption. Whether the error given is computed correctly (for a difference between methods run on the same random numbers, from the paired differences) is a reviewer's question (issue #1).

### 3.2 Plan

**Claims with no planning** (from 0.11). A plan answers whether a claim was fixed before the data that decide it. Two kinds of claim rest on something else, whatever their file's version says of their planning (claimset v0.50 §3.3.3, *Epistemic status*): a `formal` claim rests on its proof, valid or not whenever it was found; an `interpretive` claim with no test and no estimate rests on its argument (§3.1). They pay no check of this section: neither `exploratory_principal` nor `planning_unstated`, and the problems of a plan they name (`plan_anchor`, `plan_deviations`, `plan_flags`, the limitations that record deviations) cost nothing. Before 0.11 a formal claim already paid nothing for being exploratory, and its plan's problems were cut to that; a principal interpretive claim paid `exploratory_principal` (3 or 5), as if it had failed to plan a test it never claims. An interpretive claim tested under a plan (a `qualitative` test against a coding frame fixed in advance) is planned like any other.

**Design choices** (from 0.12). A `prescriptive` claim (claimset v0.51 as amended on 2026-12-19) states a choice the study makes and does not test, resting on the works, claims and proofs it cites; it has no planning (claimset rule 135). It names no plan, so the problems of a plan cost it nothing, and it pays neither `exploratory_principal` nor `planning_unstated`. What it was chosen from is a selection, though: of the works that argue for one option or another, the authors may have read only those that agree. Its plan is its search, as a review's is: a principal choice pays `review_search` (below), with or without a `review` block, at most 3 when the lab record is public and 5 otherwise. A choice resting on searches recorded under a protocol fixed before them pays nothing here. Before 0.12 a principal prescriptive claim paid `planning_unstated` (3 or 5), as if it had failed to state the plan of a test it never claims; a claimset that recorded its search paid the same as one that did not.

A claim is **planned** when its `planning` is `confirmatory` or, in a file of claimset v0.51 or earlier, `confirmatory_with_deviations` or `planned_estimate` (a value whose estimation a plan fixed in advance, claimset v0.42 §3.3.3; from claimset v0.60 `planning` has two values, and a planned estimate and a test with deviations are both `confirmatory`); it then costs nothing for being exploratory. A plan never costs more than no plan. Every planned test or estimate scores at least as high as the same claim unplanned, so the problems of a claim's plan together (`plan_anchor`, `plan_deviations`, `plan_flags`, and from 0.10 the limitations that record its deviations) cost at most what the same claim would cost unplanned; beyond that they are cut, the costliest kept first.

- `exploratory_inference`: a claim of type `associational`, `causal`, `mechanistic` or `predictive` whose `planning` is `exploratory` (or absent, when the claim is not principal). What lowers its Support is selection a reader cannot see: a result picked from many tries. Cost 5 when the claimset's lab record (`study.exploration.lab_record`) is public, so every run can be seen; 15 otherwise.
- `exploratory_principal`: a principal claim of any other type, except a claim with no planning (above), whose `planning` is `exploratory`. Which measurements a claimset reports first is a selection too, smaller than an inference's. Cost 3 when the lab record is public; 5 otherwise. Claims that are not principal cost nothing for being exploratory: a measurement that supports another claim is not a finding of its own.
- `planning_unstated` (from 0.9): a principal claim with no `planning` (claimset v0.46 requires it of every principal claim, rule 110; older files may lack it). It is read as exploratory and costs what `exploratory_inference` or `exploratory_principal` would, in their place, so that stating `exploratory` never costs more than stating nothing; the issue says the planning is not stated, so a reader does not take the claim for one its authors called exploratory. A review claim pays `review_search` instead, as below.
- `exploratory_designed` (from 0.9): an exploratory claim that names the plan of its exploration (`exploration`, a lab-record plan of kind `exploratory` or a registration, claimset v0.46 §3.3.3), when the claimset's lab record is public. The plan was recorded before the runs and every run can be seen, so a reader sees all the tries the claim was picked from. It pays this check instead of `exploratory_inference` or `exploratory_principal`: an inference costs 2 (it still suggests a hypothesis and tests none); a claim of any other type costs nothing. Its plan then counts as a planned claim's: `plan_anchor` applies to its `planned_at_anchor`, and together they cost at most what the claim would cost without the design (5 or 3). Without a public lab record the design cannot be seen, and the claim costs what it would without it.
- `review_search` (from 0.5): a review's plan is its search. A principal claim with a `review` block (claimset extension `review`, §1.2) and no plan, and from 0.12 a principal design choice (above), pays this check instead of `exploratory_principal` or `planning_unstated`, never more:
  - the claimset records no search (`study.ext.review.searches`): the claims were confirmed against works the authors knew, a selection a reader cannot see. Cost 3 when the lab record is public, 5 otherwise, as `exploratory_principal`.
  - the claimset records searches but no protocol (`study.ext.review.protocol`): 2.
  - each flag of `study.ext.review.flags` (`searched_before_protocol`, `protocol_changed_after_search`) costs 2; several are repeated problems (§3.6).

  Together they cost at most what `exploratory_principal` would. A review whose protocol was recorded before its searches, with no flag, costs nothing here.
- `plan_anchor`: a planned claim, or a designed exploration (from 0.9), whose `planned_at_anchor` is `git_remote` costs 2; `none` (or absent) costs 10. `platform`, `rfc3161` and `registry` cost nothing.
- `plan_deviations`: a test with deviations from its plan costs 5: `planning: confirmatory_with_deviations` in a file of claimset v0.51 or earlier; in a file of v0.60 or later (from 0.15), a claim whose `planning` is `confirmatory`, whose plan gives a test and not an estimate, and which a limitation of category `deviation` affects. Each deviation is recorded as a limitation of category `deviation` that affects the claim (claimset §3.3.3); lab records exported before it wrote category `analytic_flexibility` with a statement beginning "Lab run … deviated from plan …", and the rubric reads such a limitation as a deviation too. From 0.10 a deviation is charged once, as a problem of the plan: the claim pays the larger of `plan_deviations` and its deviation limitations together (counted as in §3.6), not both, and the deviation limitations of a planned claim are among its plan's problems, within the cap above. Before, the limitation was added to `plan_deviations` and fell outside the cap.
- `plan_flags`: each flag in the claim's `test.flags` or `estimate.flags` (set by the lab record, e.g. `code_changed_after_plan`, `diagnostic_missing`, `exploration_data_reused`, and from lab record v0.26 `obtained_data_reused`: a test of a result obtained before the plan, on no new data), and from 0.10 each flag an extension of the claimset format sets on the test (`ext.qualitative.test_flags`: `coded_before_plan`, `codebook_changed_after_plan`), costs 5; several are repeated problems (§3.6): 5, then 2, then 1 for each further flag. A limitation that affects the claim and names, in its statement, the plan the flags come from (the test's or estimate's `lab_plan`, such as `PL4` or `PL4.R2`) explains them: the claim pays the larger of the flags and that limitation, not both (from 0.8). Explaining a flag therefore never costs more than leaving it unexplained; only rerunning the test as planned removes it.

### 3.3 Checkable

The platform derives a claim's verifiability and its flags from the claim's record (claimset §5), so some of their causes are charged by other checks already. Each cause is charged once: these two checks count only what no other check counts.

- `verifiability`: `audit_only` costs 10; `unverifiable` costs 45 (claimset §5). From 0.10, when the claim's strongest support is `unstated` or `expert_judgement` (§3.1), the level is not counted for that support, which `support_kind` already charges at 70 or 45; material its support names that a reader cannot obtain is counted by the flag `support_material_withheld` (below).
- `verifiability_flags`: each of the claim's `verifiability_flags` costs 5; several are repeated problems (§3.6). `unstated_support` and `unanchored_plan` are not counted here: `support_kind` and `plan_anchor` already count them. From 0.10 `lab_record_withheld` is not counted when the claim pays `exploratory_inference`, `exploratory_principal`, `planning_unstated` or `review_search` at its cost for a lab record that is not public (§3.2): that cost already counts the withheld record. `support_material_withheld` (claimset v0.48: some evidence or artefact the claim's support points to is `unavailable`, `audit` or `author_only`) is counted only when the level is not: the level already counts the withheld material (from 0.10). `api_model_dependency` is not counted when every model with `weights: api_only` in the evidence the claim's support names has the role `subject` or `baseline` there (claimset §3.4): the model is what is studied, not a tool of the analysis, and a study of it cannot use another.

### 3.4 Context

- `no_scope`: a claim with no `scope`, or an empty one, costs 10. Formal claims are exempt. From 0.15 a scope whose lists are all empty is empty (claimset v0.60 writes a scope as two lists, `conditions` and `excludes`).
- `no_prior_work`: a principal claim not placed among earlier work. From 0.10 it holds what `no_references` (0.7 to 0.9) charged, so that one gap is one problem:
  - 10 when the claimset cites no work: its `references` are missing or empty. A claimset places its findings in its field by the works it cites; a relation to a claim published on EntryLib does not replace them, and neither do the cited claims and definitions of claimset v0.48 (`cited_claims`, `cited_definitions`), which are not references. This holds whatever the claim's novelty label. A simulation study related its claims to those of the review it tested, cited none of the works they rest on, and lost nothing for it until 0.7.
  - 5 when the claimset cites works but the claim relates to no work outside the claimset (no relation whose `id_type` is not `local`, no `cited` support, and from 0.10 no `depends_on` naming a cited claim), unless its novelty is `not_applicable` or `synthesis`. A synthesis (claimset v0.43) rests on cited work by definition, its own `cited` support or that of the claims it depends on (claimset rule 98), so it is never unrelated to earlier work (from 0.6).
- `no_alternatives` (from 0.12): a principal design choice (a `prescriptive` claim, §3.2) that lists no `alternatives` (claimset v0.51 as amended on 2026-12-19: the options considered and not chosen, each with why) costs 3. A reader of a choice needs what it was chosen over, and why each other option was set aside; without them the choice reads as the only one. As small as an unchecked assumption: the list is the authors' account, and whether it is complete is a reviewer's question (issue #1).
- `numbers_without_results`: a claim whose statement gives numbers that no recorded result holds costs 5: the validator's warning 17 on the claim's statement (claimset §10), which compares each number with the results and tables of the evidence the claim cites. Names with digits (`M4`, `GPT-4o`) are not numbers. Without the validator's warnings, the rule falls back to the claim's support listing no `results` while its statement gives numbers outside its mathematics, term labels and names. Formal claims are exempt.

### 3.5 Open problems

- `limitation`: each limitation that affects the claim (claimset §3.9): one whose `affects` names the claim or, from 0.10, one the claim lists in its `limitations`. Files of claimset v0.47 and earlier record the link in both directions, and v0.48 in `affects` only; either direction counts. A limitation that records a deviation from the claim's plan is counted with the plan (§3.2, `plan_deviations`). Declaring a limitation never costs more than declaring none (`no_limitation`, below), and less than the same problem found by a reviewer will cost (issue #1).

  | Impact | `none` | `partial` | `addressed` |
  |---|---|---|---|
  | `could_reverse` | 10 | 5 | 0 |
  | `could_bias_magnitude` | 6 | 3 | 0 |
  | `reduces_precision` | 3 | 1 | 0 |
  | `reduces_transferability` | 1 | 0 | 0 |

  Several limitations of one claim, its own and those it inherits, are repeated problems (§3.6), so together they cost less than twice the costliest: below 20. A limitation that only restates the claimset's declared competing interest (the validator's warning 46) costs nothing: the declaration is shown with the entry, and who did the work is for readers to weigh, not a threat to a claim.
- **Works that oppose a claim** (from 0.12, stated): the works a claim lists in its review block's `contested_by` (claimset extension `review`; from review 0.3 with the passages quoted) cost nothing. Declaring a work that argues against a claim never costs more than leaving it out, as for limitations; a page shows them with the claim (EntryLib: the tag *contested*), and how much they weigh is a reviewer's question (issue #1). They do not stand in for a limitation either: `no_limitation` still applies.
- `no_limitation`: a principal claim, not `formal`, that no limitation affects (in either direction, as for `limitation`), neither its own nor one of what it rests on, costs 10. Every finding has limits; a claim that declares none leaves a reader to find them.
- `unchecked_assumption`: each assumption the claim relies on whose `check` is `unchecked` costs 3: one in the claim's `assumptions` or, from 0.10, in the `assumptions` of the evidence its support names (a formal proof's theorem conditions, claimset §3.4); several are repeated problems (§3.6). `tested`, `sensitivity_analysed` and `untestable` cost nothing.

### 3.6 Counting

Each check has a **count**:

- `kind`: the check is one problem however often it occurs; it costs its largest instance.
- `each`: every instance (every limitation, every assumption) is its own problem.

**Repeated problems.** When one claim has several problems of the same check (several limitations, several unchecked assumptions, several flags), they are sorted from the costliest: the first costs in full, and each next one half the cost of the one before it in that order, rounded down and at least 1. Two limitations that could reverse a claim cost 10 + 5; mitigating one partly makes them 10 + 2; a third unmitigated one makes them 10 + 5 + 1. Every problem removed or mitigated therefore lowers the score, and the total stays below twice the costliest.

A problem's stated cost is the most it costs any one claim: the same limitation may cost one claim in full and another, where it comes second, half.

Problems a claim inherits from what it rests on are added to its own by the same counting: a claim and its premise both without a scope cost 10, not 20.

## 4. Display

### 4.1 Bands

| Band | Score |
|---|---|
| High | 80 and over |
| Medium | 60 to 79 |
| Low | under 60 |

The band is always shown as a word as well as a colour.

**What a band means.** A claim starts at 100 and loses the costs of its open problems, so a band is a budget of problems, and the costs (§3) are set so that a given problem falls in a given band:

- **High:** at most 20 points lost: one or two serious problems, declared (an unmitigated limitation that could reverse the claim costs 10), or a few minor ones (no scope, an unchecked assumption, a plan anchored only by a push: 10 + 3 + 2). Nothing a reader must check before relying on the claim, or one thing, and the authors say so.
- **Medium:** 21 to 40 lost: several real problems (an exploratory association whose lab record is not public, a missing scope and evidence named without the observations it reports: 15 + 10 + 10). Usable, after reading what the claim rests on.
- **Low:** more than 40 lost. Some problems put a claim here on their own: support nobody can check (`unverifiable`, 45). Not to be relied on without checking it.

Because repeated problems of one check cost half the one before (§3.6), minor problems piling up move a claim down a band without sinking it.

The edges, 80 and 60, are a judgement: they read like familiar marks, and they are not yet calibrated against how claims fare under independent review or reproduction (issue #6). A band says how well the claimset's own record supports a claim, never whether the claim is true. Changing an edge, or a cost so that a problem changes band, is a new version of this rubric (§7).

### 4.2 Dots

Every scored claim shows five dots, one per group, coloured by the points the group lost: green for 0 to 2, amber for 3 to 10, red for more than 10. A dot's explanation lists its problems. The claimset's dots are, for each group, the worst dot among its principal claims.

### 4.3 Report

The scores are also given as a plain-text report (`rubric.report`), for the authors and their agents, whether the claimset is published or not yet submitted. It holds, in this order:

- the claimset's score and band, and its lowest principal claim with that claim's score;
- optionally, the biggest issues: the problems that cost one claim the most points, most costly first;
- the claims whose novelty is in question (§6), when the close-match check was run;
- every problem that lowers a score, in the order of §5 (those of the principal claims first, most costly first), each with its check, its group, its cost, the claims it lowers and by how much (naming, for a claim that inherits it, the claim it arises in), the objects it concerns and what would remove it. A `support_kind` problem over claims that rest on different kinds of support names each kind, the costliest first (from 0.5);
- every claim's score, band and problems.

The report says only what the scores say; it adds no cost of its own. It calls the score *Support*, as this rubric does; a site that shows the score under another name passes that name (`rubric.report(scores, name="…")`), and the report uses it in place of the word, nothing else changing.

## 5. Support of the claimset

The claimset's score is the mean of the scores of its principal claims, rounded to the nearest whole number; its lowest principal claim and that claim's score are always shown with it. A claimset with no principal claim that is scored has no score. Once the claimset is published, this is its entry's score.

The mean, not the lowest: a claimset's lowest claim alone made one interpretive principal claim, or a weak one kept principal rather than moved to supporting, set the whole claimset, so that offering fewer findings paid. The lowest claim is still named beside the score, so a reader sees how far the claimset's findings differ.

The explanation of the claimset's score names its principal claims' mean and the lowest principal claim with its problems, then lists every problem still open in the principal claims and what they rest on, each once, with what it costs, the claims it concerns and what would remove it. A kind of problem stays on that list until it is removed everywhere.

## 6. Novelty

Novelty is shown as the claim's label (claimset §3.7: `no_prior_found`, `extension`, `replication`, `refutation`, and from claimset v0.43 `synthesis`; `not_applicable` shows nothing), as the authors' account, with the result of the **close-match check**:

- Every principal claim is compared with the claims of every claimset published on EntryLib before it, including the same guarantor's.
- A claimset not yet submitted (scored with `claimset score --novelty`) is compared with the claims published on EntryLib at the time. A check that was not run is reported as not run, never as no close match.
- Two statements match closely when their **similarity** (below) is at least 0.6.
- A close match is **acknowledged** when the claim has a relation (any type) to the matching claim or to its claimset, or, from 0.6, cites it (`cited` support naming it, directly or through a reference), or, from 0.10, rests on it (its `depends_on` names it, a cited claim of claimset v0.48): a synthesis that states a published claim and cites it acknowledges it, and a claim that restates a cited claim it builds on is not a restatement passed off as new. A claim is matched with or without its version (`entrylib:2026.000014@v2#C3` names `entrylib:2026.000014#C3`). Otherwise it is **unacknowledged**.
- The result is one of: no close match on EntryLib; close matches, all acknowledged; or unacknowledged close matches, listed. An unacknowledged close match puts the label in question.

**Similarity** of two statements: replace each term reference `[[ID:text]]` by its text and each mathematical expression `$…$` by nothing; lower-case; split into words (letters and digits); drop the stop words of `src/rubric/novelty.py`; reduce each word to its stem by removing one of the endings listed there; the similarity is the number of stems the two statements share divided by the number in the shorter one (overlap coefficient).

A novelty number, from a literature search, comes with the reviewer (issue #1).

## 7. Versions

A change of a cost, a band, a check or a rule is a new version of this rubric, listed below with what changed. Provisional scores are recomputed under the current version.

- **0.15** (2026-12): files of claimset v0.60, whose `planning` is `confirmatory` or `exploratory` alone and whose scope is two lists. No cost changes, and no score of a file of an earlier version changes.
  - `plan_deviations` (§3.2) is read, in a file of v0.60 or later, from a limitation of category `deviation` that affects a confirmatory claim whose plan gives a test; such a file no longer says it in `planning`.
  - `no_scope` (§3.3) treats a scope whose lists are all empty as empty.
- **0.14** (2026-12): simulations that draw only test cases, after claimset v0.51 as amended on 2026-12-20, whose simulation evidence may say what its random numbers are for (`randomness`).
  - `no_monte_carlo_error` (§3.1) is not charged on evidence with `randomness: test_cases`, whose results describe the cases run and estimate no average; and it applies to evidence with `randomness: repetitions` that lists no seeds.
  - No score of a published entry moves: no published file gives `randomness` yet. Five of the seven claims 0.13 charged check a deterministic computation on random or gridded cases (entrylib:2026.000002 C1, C3, C4 and C16, entrylib:2026.000003 C9); a new version of their entries that gives `randomness: test_cases` is not charged.

- **0.13** (2026-12): simulated output, after the erratum of 2026-12-20 to claimset v0.38 to v0.51, which no longer describes a simulation with fixed seeds as free of sampling uncertainty.
  - New check `simulation_test` (§3.1): a significance test of a claim that reports only simulated observations costs 5.
  - New check `no_monte_carlo_error` (§3.1): a principal claim that cites results of a stochastic simulation, none with its Monte Carlo error, costs 3.
  - A table column a claim cites (`E1.T1.c3`, claimset v0.51) cites the observations it reports (§3.1), as a row does: it cost 10 under `support_kind`, as naming the whole table does, though claimset v0.51 defines it as resting on every row of the column.
  - Rescored: the 24 entries published by 20 December 2026, under 0.12 and 0.13 from their published files. Nine claims in four entries move. `no_monte_carlo_error` costs 3 to entrylib:2026.000001 C1 and C4, entrylib:2026.000002 C1, C3, C4 and C16, and entrylib:2026.000003 C9; `simulation_test` costs 5 to entrylib:2026.000020 C13 and C14, which test differences between transforms on simulated series by a sign test. Claimset scores: entrylib:2026.000001 from 83 to 82, entrylib:2026.000002 from 96 to 94; entrylib:2026.000003 (91) and entrylib:2026.000020 (93) stay. No published claim cites a table column yet.

- **0.12** (2026-12): design choices, after claimset v0.51 as amended on 2026-12-19, whose `prescriptive` claims state a choice a study makes and does not test, with the `alternatives` it was chosen over.
  - A principal choice's plan is its search (§3.2): it pays `review_search` (at most 3 or 5) with or without a `review` block, and neither `planning_unstated` nor `exploratory_principal`, which it paid (3 or 5) as if it had skipped a test plan.
  - An argument from claims costs a choice 10, as it does a recommendation, where it cost 30 (§3.1).
  - New check `no_alternatives` (§3.4): a principal choice that lists no alternatives costs 3.
  - The works a claim's `contested_by` lists cost nothing, as before; §3.5 now says so.
  - No score moves for an entry published before 2026-12-19: no earlier version of the claimset format had the type `prescriptive`, and no other claim's costs change.

- **0.11** (2026-12): epistemic status, after claimset v0.50 §3.3.3. A claim's plan is weighed only where a plan can decide it.
  - Formal claims, and interpretive claims with no test or estimate, have no planning, whatever their file's version (§3.2): a principal interpretive claim no longer pays `exploratory_principal` (3 or 5) or `planning_unstated`; a formal claim's plan costs nothing, as it already did in effect.
  - An argument for an interpretive claim costs by its checks (§3.1): 10 when checked, 30 unchecked (as before), 45 disputed.
  - The lab record's flag `obtained_data_reused` (lab record v0.26) costs as the other test flags (§3.2); every flag already did, so no score moves for it.
  - Rescored: the 21 entries published on 9 December 2026, under 0.10 and 0.11 from their published files. Two claims move, both principal interpretive claims that paid for their planning: entrylib:2026.000001 C6 from 59 to 62 (the claimset stays 83), and entrylib:2026.000017 C3 from 76 to 81 (the claimset from 80 to 81). No formal claim moves: their plans' problems were already cut to nothing. No published file gives an interpretive claim `verification` yet (claimset v0.50 derives it), so no argument is charged by its checks.

- **0.10**, reading claimset v0.49 (package 0.10.1, 2026-12): in review 0.2 a passage a claim rests on is on the `cited` support entry it belongs to (`support[].ext.review.extracts`), which names its work and locator, where 0.1 put it on the claim with its reference; the rubric reads it there (§3.1). No cost, band, check or rule changed, so the rubric version stays 0.10 and no score moves.
- **0.10** (2026-12): each cause charged once and each link read wherever the file records it, from an audit of the claimset format for facts recorded twice; and the cited claims of claimset v0.48.
  - Charged once. The verifiability level is not counted for support that `support_kind` already charges (§3.3): `unstated` support cost 70 + 45, now 70; `expert_judgement` alone 45 + 45, now 45, plus 5 when the material its support names is withheld (the platform's flag `support_material_withheld`, claimset v0.48); the flag is not counted beside the level that already counts it. The flag `lab_record_withheld` is not counted on a claim whose exploratory cost already counts the withheld lab record (15 + 5, now 15). A deviation from a plan cost `plan_deviations` (5) plus its limitation (6 as the lab record exported it), outside the cap on a plan's problems; the claim now pays the larger, within the cap (§3.2).
  - Read wherever recorded. A limitation the claim lists in its `limitations`, and not in the limitation's `affects`, cost nothing and left `no_limitation` (10) charged; it now counts (§3.5). The assumptions of the evidence a claim's support names, and the premises of its warrants, are followed as the claim's own `assumptions` and `depends_on` are (§2): an unchecked theorem condition costs 3, and an argument whose premises only its warrant lists costs 10 where it cost 30 (§3.1). The flags of the qualitative extension (`coded_before_plan`, `codebook_changed_after_plan`) cost as the core's test flags do (`plan_flags`, §3.2), where they cost nothing.
  - Cited claims (claimset v0.48 `cited_claims`, and `cited` support naming a claim published on EntryLib): a claim of another entry is not scored again here and costs the claim that cites it nothing (§3.1), where it cost 100 minus its score on EntryLib, at most 20; a `depends_on` naming one passes on no problems (§2), and an argument from one costs 10, as from a claim of the file. The scores the site supplies are still accepted and change no cost. A close match with a claim the claim names in its `depends_on` is acknowledged (§6).
  - `no_references` is retired, merged into `no_prior_work` (§3.4): a principal claim of a claimset that cites no work costs 10 (it cost 5, under `no_references` or `no_prior_work`); one of a claimset that cites works, related to none of them, still costs 5. Cited claims and definitions are not references.
  - An argument from claims costs 10 only for a `methodological` claim, a recommendation; for a claim of any other type it costs 30, as an argument from nothing does (§3.1, *What an argument is enough for*). Rescoring the 19 published entries moved nine claims, each by 20 (two derivations, four explanations of results, three recommendations given another type), and one entry score, 2026.000001, from 86 to 83.
  - Files of claimset v0.48 are read (§1): the platform writes the `role`, `planning`, `verification` and novelty labels into the published file, and a field a file lacks is read as before. A plan is written once, in `plans`, and a claim names it in `plan`: the plan's anchor, flags, `lab_plan` and exploration are read as the claim's, as an earlier file writes them on the claim.
- **0.9**, names only (package 0.9.1, 2026-12-04): the score of the whole claimset is given under `claimset` (`scores["claimset"]`, and the report's line `CLAIMSET:`), where it was `paper`, and the rubric reads files of claimset v0.47, whose `paper` object is split into `study` and `entry` (§1). In EntryLib's words, a claimset becomes an entry once published, and a paper is a source publication. No cost, band, check or rule changed, so the rubric version stays 0.9 and no score moves.
- **0.9** (2026-12): planning, as claimset v0.46 records it (§3.2). An exploration designed by a plan recorded before its runs, with a public lab record, costs an inference 2 and other claims nothing (`exploratory_designed`), where it cost 5 and 3; its plan's anchor counts as a planned claim's. A principal claim that states no planning is shown as such (`planning_unstated`), at the cost it paid as exploratory, so no score of a file that states its planning moves.
- **0.8** (2026-11): a limitation that names the plan whose flags a claim has explains them, and the claim pays the larger of the two, not both (§3.2). From a study whose limitation explaining its plans' flags, as the advice for `plan_flags` asked, lowered its score by 3 points: the flags kept their cost and the limitation added its own.
- **0.7** (2026-11): `no_references` (§3.4): a principal claim of a claimset that cites no work costs 5, unless it already pays `no_prior_work`. From a simulation study whose claims related only to another claimset's and which cited nothing; its score did not show it.
- **0.6**, names only (package 0.6.1, 2026-11-16): the score is called **Support**, where it was called reliability, and the group of checks of §3.1 is shown as Evidence. No cost, band, check or rule changed, so the rubric version stays 0.6 and no score moves.
- **0.6** (2026-11): the novelty label `synthesis` of claimset v0.43, for claims that state what the works they cite establish. A synthesis costs nothing under `no_prior_work` (§3.4), since it rests on cited work, and citing a published claim acknowledges a close match with it (§6).
- **0.5** (2026-11): background and reviews. A claim with support of its own pays for a cited premise at most what an unchecked assumption costs (§2), so stating the earlier work a finding rests on never costs more than leaving it out, by more than 3. A cited claim published on EntryLib costs 100 minus its score there, at most 20 (§3.1), from scores the site supplies. Reviews: A `cited` support entry costs by how its work was read and whether the passage the claim rests on is given (§3.1: 0, 5, 15 or 20); a review's principal claims pay `review_search` for their search instead of `exploratory_principal` (§3.2). Both read the claimset extension `review`; a claimset without it scores as under 0.4. A `support_kind` problem over claims with different support names each kind (§4.3). The rubric reads each claim's record, not a declared kind of work (§2).
- **0.4** (2026-11): planned estimates (claimset v0.42) are planned claims (§3.2): no cost for being exploratory, `plan_anchor` as for a confirmatory claim, and the flags of `estimate.flags` (among them `diagnostic_missing`) cost as a test's do.
- **0.3** (2026-11): from a study with claimset-lab whose scores rewarded leaving things out.
  - A plan never costs more than no plan (§3.2): exploratory principal claims of any type cost 3 or 5 (`exploratory_principal`); a plan anchored by a push costs 2; a plan's problems together cost at most what the claim would cost unplanned.
  - Declaring limitations never costs more than declaring none (§3.5): their costs are halved (could reverse 10, could bias 6, precision 3, transferability 1), and a principal claim that declares none costs 10 (`no_limitation`). A limitation that restates the declared competing interest (warning 46) costs nothing.
  - Evidence named without the observations the claim reports costs 10 (§3.1); an argument from claims the file scores costs 10, not 30.
  - `numbers_without_results` uses the validator's warning 17, and names with digits are not numbers (§3.4).
  - `api_model_dependency` costs nothing when the API-only model is what is studied (§3.3).
  - The claimset's score is the mean of its principal claims, with the lowest shown (§5).
  - Inherited problems are reported with the claim they arise in (§2, §4.3).
- **0.2** (2026-11): repeated problems on one claim cost half the one before instead of being capped (caps made a partial mitigation worth nothing once the cap was reached); a problem's stated cost is the most it costs any one claim.
- **0.1** (2026-11): first version.
