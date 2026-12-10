# Candles

Terminal stock charting and regression app in C, with Python helpers.

## Commands
- Build: `make`
- All tests (about 20 s, offline): `make check`
- Memory and undefined-behavior checks: `make check-sanitize`
- One C test: `make tests/bin/io && tests/bin/io` (names are in the Makefile's `TEST_NAMES`)
- One Python test file: `python3 -m unittest tests.test_helper`
- Run `make clean` before changing compilers or build flags.

Finish with `make check` passing, and report the command and its result.

## Don't touch real user data
Settings live in `~/.config/candles/`. Run the app with `HOME="$(mktemp -d)" ./candles`.

## Easy to get wrong
- Stock CSV columns are `date,open,close,high,low`, which is not the usual order.
- `configure()` in `regression.c` uses positional menu indexes, so adding a row shifts the actions after it.
- Graph files and the saved regression form are versioned. Keep older versions loading.
- Strategy names and dispatch are repeated in `main.c`, `chart.c`, `swing.c` and `state.c`. Change them all together.
- Some tests `#include "../regression.c"` to reach private functions, so renaming a static can break them.

## Agent security rules
- API keys reach `dataset_agent.py` only through stdin, never as arguments, in the environment, or in model messages.
- Commands never run without the Landlock sandbox. Don't add a fallback.
- Don't write model names in code. They come from the vendor's list.
- A new vendor needs a class in `VENDORS` and an entry in `agent_vendors`.

## Conventions
- Use Git for history. Don't create numbered folder copies.
- Match the style of the file you're editing, and don't reformat unrelated code.
- Add user-visible changes to the newest version at the top of `CHANGES.md`, and update `README.md`.
- For design background and manual checks, see `docs/DEVELOPMENT.md`.
- Open bugs and planned work are in `TODO.md`.
