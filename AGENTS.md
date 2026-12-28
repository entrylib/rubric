# Working on this repository

- `RUBRIC.md` is normative. Change it first, then `src/rubric/rubric.json` and the scorer, then the tests.
- Any change to a cost, band, check or rule is a new rubric version: raise `version` in `rubric.json`, the title of `RUBRIC.md` and `version` in `pyproject.toml`, and list the change under *Versions* in `RUBRIC.md`.
- The package's version tracks its changes. Every pull request that changes the package (its Python or `rubric.json`) raises `version` in `pyproject.toml`: with the rubric's version when a cost, band, check or rule changes (rubric 0.15 is package 0.15.0), and the third number alone (0.15.0 to 0.15.1) for a fix that changes no score. Raise it from the version on `main` when you open the pull request, and again if another pull request raised it first. A change to text alone (README, this file) or to tests alone does not.
- Every check needs a test: a case that triggers it with its cost, and one that does not.
- Scores rest only on the published claimset file and what the site supplies to the scorer: for novelty, the claims it finds. The scorer still accepts the scores of the cited claims published on EntryLib that the site supplies (`cited`), but from 0.10 they change no cost: a cited claim is scored in its own entry. Nothing in the rubric reads the network or the portal's database.
- The claimset format belongs to the `claimset` package; this repository reads published files and never reimplements their validation.
- A change the rubric needs in the format is proposed in the claimset repository's `spec/NEXT.md`, with the study that prompted it, and released with a version of the format (its `AGENTS.md`, *Changing the format or the lab*). A wording check that cannot be decided from the file is advice of the `claimset` tool, not a cost here.
- Standard library only; Python 3.10+. Before committing a change to Python code or to `src/rubric/rubric.json`, run `python3 -m unittest discover -s tests`; a change to text alone needs no test run.
- Text is written for LLM readers as much as for people: plain, explicit, one meaning per term.

## Pull requests

- Keep the description short: a bulleted list of what was done, each item one or two sentences. No other sections.
- Pull requests are reviewed and merged by a maintainer, never by the author's agent.
