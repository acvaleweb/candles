# Developing Candles

This covers what the code and the [README](../README.md) don't: why parts of the design are the way they are, where it is weak, and what to check by hand. Run commands from the repository root.

## Tests

`make check` needs a C compiler, `make` and Python 3 with its standard library. It runs offline, and Python tests create their own pseudo-terminals. Tests use private temporary folders and a private `HOME`, so they don't touch your data or settings.

```sh
make check            # everything
make check-c          # C tests only
make check-python     # Python tests only
make check-sanitize   # C tests with address and undefined-behavior checks
make CC=clang TEST_BUILD=tests/bin/clang check-c
```

Run `make clean` before changing the compiler or build flags in an existing build directory. Build output goes to `tests/bin/`, and sanitizer output to `tests/bin/sanitize/`. `make check-sanitize` doesn't instrument the executable used by the Python terminal tests. [CI](../.github/workflows/tests.yml) runs the full suite and the sanitizers with GCC and Clang.

| Test | Covers |
| --- | --- |
| `tests/regression_math.c` | Fitting, tests and intervals against closed-form results. Links only the numerical object and `-lm` |
| `tests/model_selection.c` | Unique candidate subsets, and repeated cancel and reopen, with menu and state calls replaced |
| `tests/regression_pipeline.c` | Date pairing, changes, sampling, form storage, and every graph file version, with real persistence in a temporary home |
| `tests/io.c` | Stock and dataset files, aggregation, importing |
| `tests/indicators.c` | Indicators and strategies |
| `tests/state.c` | Settings, saved views and forms, the API key registry |
| `tests/diagnostics.c` | Residual statistics and histograms |
| `tests/input_live.c` | Prompt editing and live candle updates |
| `tests/grabber.c` | The helper message protocol, with fake helpers |
| `tests/test_helper.py` | `grabber.py`, with Yahoo replaced |
| `tests/test_dataset_agent.py` | The agent with the API replaced, plus the real sandbox. Sandbox tests skip on kernels without Landlock |
| `tests/test_terminal.py` | The real program through a pseudo-terminal, with a local stand-in for the Mistral API |

**What the tests don't prove:**

- No test contacts Yahoo or Mistral, so real keys, listed models and web search are unproven. See [the dataset agent checks](#dataset-agent-1).
- Fonts and real terminals aren't covered.
- Shapiro–Wilk tests check small analytic cases and invariants, and aren't a full external validation of every p-value.
- High-degree search and nonlinear candidate scoring aren't exhaustively validated. [`TODO.md`](../TODO.md) lists a confirmed bug in the latter.

## Design notes

### Dataset agent

`dataset_agent.py` is a separate process, started by `grabber.c` and speaking the same line protocol as `grabber.py`. It uses only the Python standard library and calls the vendor's HTTP API directly.

**Vendors.** A vendor is a small interface in the helper: model names, a model's reasoning levels, one completion with tools, and web search, using neutral message and tool shapes. The agent loop knows nothing else about a vendor. To add one, add a class to `VENDORS` and an entry to `agent_vendors` in `agent_keys.c`. A test checks that the two tables agree.

**Keys.** `agent_keys.c` owns the registry, in a `0600` file that isn't encrypted, and has no notion of kinds of keys. The C side loads it only when needed and wipes its copy. The helper gets the key as the first line of its input and keeps it only in memory. API calls refuse redirects, because `urllib` would otherwise repeat the `Authorization` header to the new host. A base URL override must be `https` or this machine.

**Sandbox.** The model works through a shell in a temporary directory, using `run_command`, `web_search`, `finish` and `give_up`, with no data-specific tools.

- Commands enter Landlock through `Sandbox`, in the child just before `exec`, with an environment built from nothing.
- A Landlock rule grants a whole tree, so library folders are granted entry by entry. This leaves out `site-packages`, `dist-packages`, `ensurepip` and Debian's `python3` folder, and `/usr/local` isn't granted at all.
- Python's library folder also has a list-only rule, because imports need to list it.
- Each run first proves the sandbox holds, using a canary file outside it. There is no fallback to running unconfined.
- The network is open by design, so commands can reach local addresses.

**The helper stays outside the sandbox,** because it holds the key. So it never opens paths in the working directory, where a symbolic link could redirect it, and reads and writes there only through sandboxed commands.

**Ending a run.** No call has a time limit: calls wait until they finish or the user cancels from `main.c`, which stops the process and its commands. Only the model ends a run, and a reply with no tool call is first answered with a request to carry on.

`finish` validates the file and writes a normalized CSV and a `.sources.txt` beside the working directory. `main.c` shows the dialog, then imports the CSV through `data_import_as`, the same path as a user-selected file. It has to do this before stopping the helper, which removes the folder. Text from the network is stripped of control characters before it reaches the terminal.

### Numerical boundary

`regression_types.h` and `regression_math.h` don't depend on the terminal, menus, stocks or settings. The graph owns its x, y and fitted arrays, and numerical functions borrow them without saving state or doing terminal I/O. In a term mask, bit k selects power k, and a zero mask on an older saved model means all powers through the saved degree.

### Generation results

Generation returns an explicit success, cancel or error result. The public menu returns 1 for a ready graph, 0 for cancellation and -1 for an error. Cancellation must never open a graph with empty arrays.

### Saved formats

The regression form is a positional, versioned record in `graphs.conf`, and graph files use their own versioned text format. Keep older versions loading when changing either.

## Known weak spots

- **Search cost:** candidate search stores every successful fit before keeping ten, and both the enumeration and its memory grow exponentially.
- **`regression.c` does too much:** date alignment, change sampling, persistence, menus and all graph viewers live together. They could be separated in behavior-preserving steps.
- **Positional and inferred data:** form actions use positional menu indexes, and some saved graph metadata is inferred from description text. Named actions and explicit metadata would reduce the coupling.
- **Strategies:** names and dispatch are repeated across modules, and chart drawing recalculates indicators and strategy prefixes on redraw. A shared registry and a calculation cache would address these.

## Manual checks

Use disposable CSVs and data folders, and start the app with a temporary home. Leave live mode off unless you are testing the helper.

```sh
HOME="$(mktemp -d)" ./candles
```

### Candidate selection and cancellation

1. Choose overlapping series with at least four pairs, variation in x, and a noisy relationship. Select the polynomial family and maximum degree 3, with exact-degree fitting off.
2. Generate. If candidates pass the Cp filter, the picker should show at most ten, sorted by nondecreasing AIC. At degree 3 there are at most seven subsets before filtering.
3. Press `Esc` in the picker. The stock viewer should still work. Press `g` and generate again.
4. Select a candidate and press `p`. The equation should match the retained terms. Similar rounded numbers in the menu don't prove two models are duplicates.

A dataset may produce fewer than ten candidates, no sparse models, or no candidate passing Cp, and the full reference fit can fail before the picker opens. Record the data and settings when a result looks wrong.

### Exact degree and inference

1. Turn on exact-degree fitting, choose degree 3 and leave alpha empty. There should be no picker, and all four polynomial terms should remain.
2. Set alpha and turn on term removal. In `p`, the highest power and intercept stay, and lower powers may go. P-values at or below alpha are green, those above it are red, and unavailable ones have no color.
3. Test degrees 0 and 1 for constant and straight-line fits. Degree 1 has no removable intermediate slopes.
4. Toggle standardization and compare full polynomial predictions. Coefficients and intercept p-values can change while the curve stays the same.
5. For a positive response, test log y. The equation and tests should be logarithmic, and the plotted response should stay on its original scale.
6. Test both shifted families at low degrees. Check for successful curves, the shift in `p`, and clear errors on unsuitable input.

### Alignment and change sampling

Use small date and value files where you can check endpoints by hand. Cover:

- Forward and backward changes
- Closest point and calendar-day periods
- All observations and sampled endpoints
- Independent x and y periods
- Percentage, absolute and log returns

Include a weekend, a missing trading date, a zero starting value, and both zero-change filters. Previous-close matching must never use a future stock close.

### Viewers and saved graphs

- Save with `s`, edit the suggested filename using the arrows, and reopen it through `g`. Check the points, curve, retained terms and saved alpha.
- Toggle `p` and `i`. Each should replace the other, pan and zoom should still work, and clicks inside the panel shouldn't select coordinates.
- Open residuals with `h`. Test `j`, `n`, `k` and `t`, plus pan and zoom.
- Test `b` and `e`. Inside `e`, test `p` and `m`.
- Resize to small and large terminals. Check axes, panel clipping, and how Braille lines and points layer.

### Dataset agent

Use real keys and a temporary `HOME`.

1. Add a Vibe key and a Studio key under different names.
2. For each, open **Agent model**, check the list, choose a model, and request a daily public series. `.sources.txt` should name that key and model, and the first and last rows should match the source.
3. Switch between the keys. Each should keep its model.
4. Choose a reasoning level, change model and change back. The level should return and appear in `.sources.txt`.
5. Add an invalid key. The message should be clear.
6. Request a longer range than a source returns at once. The result should cover all of it. Read the commands in `.sources.txt`.
7. Request something that doesn't exist. The agent should give up in the box, and nothing should be saved.

## Reporting failures and performance

Include the model family, maximum or exact degree, standardization, alpha, sampling and change settings, accepted point count, and data that reproduces the problem. Keep fitting errors, unavailable inference and cancelled menus distinct.

Measure timing and memory on the actual dataset and hardware. Search tries `2^(d−1)` subsets at each positive degree `d` and stores every successful candidate's predictions, so the form's cap of 25 isn't a practical limit for search. Nonlinear fits add iterative work per candidate, so account for that before running high-degree performance tests.
