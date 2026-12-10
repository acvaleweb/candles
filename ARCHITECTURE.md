# Candles architecture

The [README](README.md) is the user manual. This document describes the current code boundaries, not a proposed replacement architecture.

## Data flow

`main.c` owns application state, the daily stock, any aggregated candles, live-helper state, and the stock view. It dispatches input and passes the selected data to the renderer. `grabber.c` communicates with the Python helper; completed rows are written through `stock.c`, while live readings update the in-memory stock.

Regression generation reloads the selected daily CSV/data files. `regression.c` aligns dates, applies previous-close matching, point sampling, change endpoints, zero filters, and logs. It passes finite paired arrays to `regression_math.c`, applies model-selection policy, then opens a viewer. The viewers and graph file handling remain in `regression.c`.

## Dataset agent

`dataset_agent.py` is a separate process started by `grabber.c` on its own `Grabber`, using the same line protocol as `grabber.py`. It uses only the Python standard library and calls the vendor's HTTP API directly.

Vendors sit behind a small interface in the helper: a list of model names, the reasoning levels of a model, one completion with tools, and web search, using neutral message and tool shapes. The agent loop knows nothing else about a vendor, and no model name is written in the code: names come from the vendor's list. Adding a vendor means a new class in `VENDORS` and an entry in `agent_vendors` in `agent_keys.c`; a test checks that the two tables agree.

`agent_keys.c` owns the registry: user-named keys, the active key, each key's model, and the reasoning level of each key and model pair, in a `0600` file that is not encrypted. It does not know kinds of keys. The C side loads the registry only when needed and wipes its copy. The helper gets the key as the first line of its input, never as an argument, and keeps it only in memory. API calls refuse redirects, because `urllib` would otherwise repeat the `Authorization` header to the new host, and a base URL override must be `https` or this machine.

The agent has no time limits: calls wait until they finish or the user cancels from `main.c`, which stops the process and any commands. The number of model turns comes from `agent_max_steps`.

The model works through a shell in a temporary directory, not through data-specific tools: `run_command`, `web_search`, `finish` and `give_up`. Commands run under Landlock, entered by `Sandbox` in the child just before `exec`, with an environment built from nothing. Rules grant writes in the working directory and reads of system programs and libraries. A Landlock rule grants a whole tree, so library folders are granted entry by entry, leaving out `site-packages`, `dist-packages`, `ensurepip`, and Debian's `python3` folder; `/usr/local` is not granted at all. Python's library folder additionally has a list-only rule, because imports need to list it. Each run first proves the sandbox holds, using a canary file outside it, and refuses to continue if not. There is no fallback to running unconfined. The network is open by design, so commands can reach local addresses.

The helper itself stays outside the sandbox, because it holds the key. It therefore never opens paths in the working directory, where a symbolic link could redirect it: it reads and writes there only through sandboxed commands. API calls refuse redirects, and the key is never in the model's messages or the commands' environment.

The model ends a run with `finish` or `give_up`; a reply with no tool call is first answered with a request to carry on. `finish` validates the file and writes a normalized CSV and a `.sources.txt`, including every command, beside the working directory. `main.c` waits in a modal loop, shows a dialog with the model's description and the computed row count and date range, then imports the CSV through `data_import_as` under the chosen name, the same path as a user-selected file, before stopping the helper, which removes the folder. Text from the network is stripped of control characters before it reaches the terminal. Provenance is only what the model states and the recorded commands; the program cannot verify it.

## Numerical boundary

`regression_types.h` has no terminal, menu, stock, or settings dependencies. It defines `RegressionModel`, `RegressionGraph`, and model-family identifiers. The graph owns its x/y/fitted arrays; `regression_graph_free()` releases them. Numerical functions borrow these arrays and do not save state or perform terminal I/O.

`regression_math.h` exposes fitting/evaluation, term-mask helpers, coefficient tests, the polynomial overall F test, and confidence/prediction intervals. Its fit caller supplies prediction storage and a term mask. Bit k selects power k; zero masks on older saved models mean all powers through the saved degree.

The extraction preserves the existing algorithms: normal equations for polynomial fitting, damped nonlinear least squares for shifted families, and Jacobian-based nonlinear inference. It does not change standardization, model selection, graph formats, or settings formats. Log-y coefficient tests operate on the fitted log-response scale; interval routines retain their existing log-to-original-scale transformations.

`tests/regression_math.c` links only the numerical object and the math library. Integration tests in `tests/model_selection.c` and `tests/regression_pipeline.c` include the regression implementation to reach private search, preparation, and persistence functions. The selection test replaces menu/state calls; the pipeline test uses real persistence in a temporary home. The wider suite also exercises modules directly and drives the real app through pseudo-terminals; see [TESTING_GUIDE.md](TESTING_GUIDE.md).

## Model selection and persistence

With exact-degree fitting off, selection estimates a reference variance from the full maximum-degree fit, enumerates subsets containing the intercept and highest power, filters by Cp, and offers up to ten models ranked by AIC. Significance trimming is used in exact-degree mode. User-facing details and formulae live in the [model-selection section of the manual](README.md#choosing-a-model).

Generation returns an explicit success/cancel/error result to its menu wrapper; the public menu returns 1 for a ready graph, 0 for cancellation, and -1 for an error. Cancellation must never open a graph with empty arrays.

Regression form persistence currently uses a positional, versioned record inside `graphs.conf`; the parser supports historical versions. Graph files use a separate versioned text format and save model coefficients, term masks, paired observations, predictions, and descriptions. Preserve legacy loading when changing either format. A graph file does not contain a complete copy of its original source CSVs.

## Remaining boundaries to improve

- Candidate search still stores all successful fits before retaining ten. Both subset enumeration and its memory use grow exponentially; extracting the numerical functions does not solve that cost.
- Date alignment, change sampling, persistence, menus, and all graph viewers remain together in `regression.c`. These can be separated in later behavior-preserving steps.
- Generator actions use positional menu indexes. Some saved graph metadata is inferred from the description text. Named actions and explicit metadata would reduce coupling.
- Strategy names and dispatch are repeated across modules, and stock rendering recalculates indicators/strategy prefixes during redraw. A shared strategy registry and invalidated calculation cache would address those separately.

## Modules

| File | Responsibility |
| --- | --- |
| [main.c](main.c) | Main input loop, selections, persistence calls, live workflow. |
| [terminal.c](terminal.c) | Terminal mode, input/mouse reports, resize handling, buffered rendering. |
| [chart.c](chart.c) | Candles, axes, indicators, mouse inspection, measurement. |
| [stock.c](stock.c) | Stock folder scanning, CSV parsing/writing, candle aggregation. |
| [indicators.c](indicators.c) | Volume mean, Bollinger bands, and RSI calculations. |
| [swing.c](swing.c) | Swing strategies and indicator CSV export. |
| [data.c](data.c) | Two-column data import, scanning, loading, and agent source notes. |
| [regression.c](regression.c) | Regression form, sample construction, model selection, graph files, and viewers. |
| [regression_math.c](regression_math.c) | Numerical fitting, evaluation, coefficient/F tests, confidence and prediction intervals. |
| [regression_types.h](regression_types.h) | Model family identifiers and plain model/graph data structures. |
| [regression_math.h](regression_math.h) | Numerical API and inference result types; independent of terminal/configuration headers. |
| [residuals.c](residuals.c) | Residual statistics, Shapiro–Wilk normality test, density histogram. |
| [scale.h](scale.h) | Shared vertical label spacing. |
| [menu.c](menu.c) | Prompts, masked prompts, selection menus, searchable pickers, centered dialogs. |
| [settings.c](settings.c) | Configuration defaults and parsing, including helper paths and `agent_max_steps`. |
| [state.c](state.c) | Saved folder/ticker, chart profiles, regression form. |
| [grabber.c](grabber.c) | Starting and communicating with the Python helper. |
| [grabber.py](grabber.py) | History/live requests, exchange-session state, split checks. |
| [dataset_agent.py](dataset_agent.py) | Vendor interface and Mistral, the agent's tool loop, the Landlock sandbox, validation of the delivered file. |
| [agent_keys.c](agent_keys.c) | Registry of named API keys, the active key, each key's model, and reasoning per key and model. |
| [live.c](live.c) | Applying live readings to in-memory stock candles. |
| [Makefile](Makefile) | Build, clean, and automated checks. |
