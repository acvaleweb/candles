# Changelog

## 4.2

- Add a dataset agent under `d` → Agent: describe a dataset and receive a `date,value` series in the data folder, with a `.sources.txt` of its origin. Calls the vendor's API directly; Mistral is the first vendor, behind an interface for others.
- Add `d` → Agent key and Agent model: register up to 32 named API keys, choose the active one, and choose each key's model from the vendor's live list. Keys are stored unencrypted in a `0600` file.
- Give the agent a shell in a temporary directory, confined by Linux Landlock, with vanilla Python and the network. It ends the work itself with `finish` or `give_up`. A centered box shows its description of at most 30 words beside the row count and date range computed from the file, and the user chooses the file name.
- Add `d` → Agent reasoning, remembered per key and model. The agent has no time limits or size caps, `agent_max_steps` sets its turns (default 264), and Ctrl+C cancels it.
- Expand `make check` to nine C programs plus offline helper and real-terminal tests. Cover CSV/data IO, indicators and strategies, settings, live updates, residual diagnostics, regression sampling and graph persistence.
- Add `make check-sanitize` with fatal address/undefined-behavior checks and isolated test build outputs.
- Add GitHub Actions checks for GCC and Clang on pushes and pull requests.

- Extract regression fitting, evaluation, statistical tests, and intervals into a numerical module with no terminal or configuration dependencies. Preserve calculation algorithms and selection behavior.
- Add standalone numerical checks against closed-form OLS, coefficient tests, mean/prediction intervals, sparse models, log-y transformations, and shifted-family fits.
- Consolidate regression usage into README, and design notes and manual checks into `docs/DEVELOPMENT.md`. Remove overlapping implementation reports and unverified performance estimates.
- Clarify Git ignore rules for application/test binaries, compiler output, coverage files, and Python caches. No build artifacts were tracked at the time of the audit.

## 4.1

- Enumerate only optional powers below the required highest degree, so each candidate model occurs once.
- Distinguish cancelled model selection from successful generation. Esc returns to the stock viewer without opening an empty graph.
- Add `make check` coverage for unique subsets and repeated cancel/reopen/select cycles without reading or writing the user's configuration.

## 4.0

- Add exhaustive term-subset search within the selected model family.
- Filter candidates by Mallows' Cp and offer up to ten candidates ranked by AIC.
- Retain direct fitting and significance-based intermediate-term removal through exact-degree mode.

Earlier source snapshots are retained outside this checkout in the workspace's `legacy/` folder. Git history is used for new source versions.
