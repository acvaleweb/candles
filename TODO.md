# To do

## Bugs

- [ ] **A fresh regression form always fails.** Default settings (maximum degree 1, exact degree off) end in `No models with Cp < p found`. The full model's Cp equals p, so it can't pass the `Cp < p` filter, and at degree 1 it is the only candidate. The full model is also left out at every higher degree. Consider making exact degree the default or relaxing the filter. Then simplify the README tutorial and its troubleshooting notes. See `regression.c:918-923`.
- [ ] **AIC and Cp are wrong for shifted families.** `calculate_model_sse` (`regression.c:589`) always evaluates a plain polynomial and ignores the family. In a test, the error it used was 3,530 instead of 0.07 for the exponential, and 1.7 million instead of 11.6 for the logarithmic. Plain polynomials are correct. Remove the "Known issue" and shifted-family limitation notes from the README once fixed.
- [ ] **Alpha wording is outdated.** Saved graph settings can say "trailing terms" or "all slope terms" (`regression.c:500`), and the prompt says "empty = adjusted R2" (`regression.c:1190`). In the search mode, alpha only colors p-values and removes nothing. The `__sparse` filename token (`regression.c:525`) has the same problem. Update the README's note on this once fixed.
- [ ] **The y axis has the wrong label.** The form calls it "Explanatory / y" (`regression.c:1222`, and the source and stock menus at `:88` and `:92`), but y is the response. Update the README's wording once renamed.
- [ ] **A dead setting is written to new config files.** `swing_wick_ratio` is parsed and saved but never used (`settings.c:56`). Remove it and the README's note about it.
- [ ] **The saved graph picker isn't sorted.** It lists files in directory order (`regression.c:395-410`), while the stock and dataset lists are sorted.
- [ ] **Check how residual histograms draw.** In a real screenshot (`docs/images/residuals.png`), bars look broken near the peak, with gaps and offset pieces around the normal curve. The cause isn't confirmed. It may come from `histogram_cells` (`regression.c:1742`). Retake the screenshot if this changes.

## Documentation

- [ ] Make a full wiki for the project, then replace the README with something simpler and straightforward. The new README can be incomplete, because the wiki will hold the details. The current README is good for now, but it is getting big and a bit dense. The wiki is written for people and `AGENTS.md` for agents, so some facts can appear in both.
- [ ] Cover these terms in the wiki's developer pages. They were in `ARCHITECTURE.md` and `TESTING_GUIDE.md`, and `docs/DEVELOPMENT.md` left them out because they can be found in the code:
  - `RegressionModel` and `RegressionGraph`: the plain model and graph data structures in `regression_types.h`.
  - `regression_graph_free()`: releases the arrays a graph owns.
  - `Grabber`: the state of a running Python helper (`grabber.h`).
  - `stock.c`: stock folder scanning, CSV reading and writing, and candle aggregation.
  - `-DNDEBUG`: tests keep assertions on even if the normal build flags contain it (`-UNDEBUG` in the Makefile).

## Attention: no action decided yet

Nothing at the moment.
