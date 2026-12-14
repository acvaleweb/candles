# Candles

Candles is a stock charting and regression tool that runs in your terminal. You drive it with the keyboard and mouse, and your prices stay in plain CSV files that you can read and edit.

![NVDA daily candles with Bollinger bands and volume, and one clicked candle's values on the top line](docs/images/chart.png)

With Candles you can:

- **Chart stocks** as daily, weekly, monthly or yearly candles, with volume, Bollinger bands and RSI.
- **Download prices** from Yahoo Finance and follow today's candle, refreshed about once a minute.
- **Score candles** with five built-in strategies, and export the scores as data.
- **Bring in other data** by importing a CSV or asking an AI agent to find and build a dataset.
- **Test relationships** by fitting a regression between any two of: a stock, a dataset, or time. You can then inspect the fit with coefficient tests, confidence bands, prediction intervals and residual plots.

![A straight line fitted to INTC against AMD, with 95% confidence bands around it](docs/images/regression-graph.png)

| If you want to | Go to |
| --- | --- |
| Install it | [Install](#install) |
| Learn it step by step | [Tutorial](#tutorial-your-first-chart-and-regression) |
| Do a specific task | [How-to guides](#how-to-guides) |
| Look up a key, option or file format | [Reference](#reference) |
| Understand how results are calculated | [Explanation](#explanation) |

## Install

Candles runs on Linux and other POSIX systems. There is no native Windows version.

| To use | You need |
| --- | --- |
| Charts and regressions from CSV files | A C compiler with GNU C11 support and `make` |
| Downloads and live prices | Python 3, the `yfinance` package and internet access |
| The dataset agent | Python 3, a Mistral API key, internet access, and Linux 5.13 or newer with Landlock enabled |

Your terminal needs 24-bit color, mouse reporting, and a monospace font with Unicode block, box and Braille characters. The window must be at least 60 columns by 10 rows, and a larger one works better for indicators and regression headers.

Build and start the program:

```sh
git clone https://github.com/acvaleweb/candles.git
cd candles
make
./candles
```

Keep `grabber.py` and `dataset_agent.py` in the same folder as the `candles` program. There is no install step and no command-line options: everything happens inside the app.

### Set up downloads

Skip this if you will only use CSV files you already have.

1. Install `yfinance` in a virtual environment:

   ```sh
   python3 -m venv ~/candles-venv
   ~/candles-venv/bin/python3 -m pip install yfinance
   ```

2. Start Candles once, then quit with `q`. This creates its settings file.
3. Add this line to `~/.config/candles/settings.conf`, using the real absolute path to your environment:

   ```ini
   python = /home/you/candles-venv/bin/python3
   ```

4. Start Candles again.

If `python` is not set, Candles runs `python3` from your `PATH`.

## Tutorial: your first chart and regression

In this tutorial you download a stock, explore its chart, and fit a straight line to its price over time. It takes about five minutes and needs [downloads set up](#set-up-downloads).

If you would rather use your own file, save it in the [stock CSV format](#stock-csv-format) as `~/stock-data/SPY.csv` and skip steps 4 to 6.

### Get some data

1. Create a folder for your data:

   ```sh
   mkdir ~/stock-data
   ```

2. Start Candles with `./candles`. The screen says no folder is loaded.
3. Press `f`, type `~/stock-data` and press `Enter`.
4. Press `s`, type `SPY` and press `Enter`. The screen says there is no data for SPY yet.
5. Press `l` to start live mode. Candles downloads the full daily history, saves it as `SPY.csv`, and draws the chart.
6. Press `l` again to stop live mode.

### Explore the chart

1. Press the arrow keys to move around, `z` and `x` to change the candle width, and `c` and `v` to zoom the price scale.
2. Left-click a candle. The top line shows its date, open, close, high and low, plus a strategy score. Right-click to clear it.
3. Press `k`, `b` and `r` to turn on volume, Bollinger bands and RSI. Press them again to turn them off.
4. Press `p` and choose `week` to see weekly candles.

Candles remembers this view for SPY the next time you open it.

### Fit a regression

Now fit a line through SPY's closing prices over time.

1. Press `g` and press `Enter` on **Generate regression**. A long form opens, but you only need three of its rows here.
2. Choose **Explanatory / y**, then **Stock**, then **SPY**. This is the value being explained.
3. Choose **Regressor / x**, then **Time**.
4. Move to **fit exactly this degree** and press `Enter` so it shows `[o]`.
5. Move to **Generate regression** at the top and press `Enter`.

The graph shows each day's close as a dot and the fitted line through them. The header shows the adjusted R²: the closer to 1, the more of the price movement the line accounts for.

6. Press `p` to see the equation and its statistical tests, then `p` again to close them.
7. Press `s` and `Enter` to save the graph.
8. Press `Esc` to return to the chart, and `q` to quit.

You now have a chart, a saved graph, and a data folder that Candles will reopen next time. To go further, try [changing what the graph measures](#build-a-regression-graph) or [adding another dataset](#import-a-dataset).

## How-to guides

### Open a folder and add stocks

A data folder holds one CSV file per stock, named after its ticker. See [folder layout](#folder-layout).

- **Open a folder:** press `f`, enter the path and press `Enter`. A leading `~` works.
- **Switch stock:** press `s`, type the start of the name to filter the list, and press `Enter`.
- **Download a new stock:** press `s`, type the ticker and press `Enter`, then press `l`. Include the exchange suffix when there is one, as in `PETR4.SA`.

If no folder is open when you download, Candles creates `stocks/` in the directory where you started it. No file is created until the download succeeds.

With no stock loaded, the chart keys do nothing. `d` and `g` still work even though the footer hides them, so you can import data into an empty folder.

### Inspect a candle

Left-click anywhere in the column above or below a candle. The top line shows that candle's date, open, close, high, low and strategy score. The height of your click marks a price on both scales.

Right-click to clear it.

### Measure a price move

1. Press `h`.
2. Left-click the first price.
3. Left-click the second price.

The top line shows the percentage change from the first price to the second, based on the height of your clicks. Press `Esc` or right-click to cancel before the second click. Your next action clears the result.

### Change the candle period

Press `p` and choose day, week, month or year. Each candle combines the first open, last close, highest high, lowest low and total volume for that period. The most recent candle may cover an incomplete period.

Your CSV file stays daily. Weeks start on Monday, and each candle is dated by the first day of its period.

### Show indicators

| Key | Indicator | Where it appears |
| --- | --- | --- |
| `k` | Volume and its moving average | Lower panel |
| `b` | Bollinger bands | Over the candles |
| `r` | RSI, with its upper and lower limits | Lower panel |

Volume and RSI share the lower panel, with RSI drawn on top and RSI's limits replacing the volume label on the scales. RSI values beyond a limit change color. If the window is too short, the lower panel is left out.

Indicators are calculated on the candles you are viewing, so a 20-period band on weekly candles uses 20 weeks. They appear once enough candles exist. Change their lengths and limits in [settings](#settings).

### Follow live prices

Press `l` to start and `l` again to stop.

1. Candles downloads any finished days your file is missing and saves them.
2. It then refreshes today's candle about once a minute.

Today's candle stays in memory. When you stop live mode, the chart returns to what the file holds. Switching stock or folder also stops it.

The live price appears on both scales, colored by whether it is above or below today's open. The price scale stays fixed during live updates, so if the label disappears, press `v` to zoom out or use the arrows. The top line shows `pre-market`, `after hours` or `market closed` outside regular hours, and pre-market and after-hours trades count toward today's candle.

Downloaded prices are adjusted for splits and not for dividends. If a split appears in the days being downloaded, Candles replaces the whole file so that old and new prices match.

### Score candles with a strategy

1. Press `j` and choose a strategy. Your choice is remembered.
2. Left-click a candle. Its score appears at the end of the top line, or `n/a` if there isn't enough earlier data yet.

The score uses the candles you are viewing. See [strategies](#strategies) for what each one measures.

### Export a strategy as a dataset

1. Open the stock you want.
2. Press `d`, choose **Generate**, then choose a strategy.

Candles writes the scores to the `data/` folder, where you can [use them in a regression](#build-a-regression-graph). Scores always use daily candles. Generating again replaces the file, and any open live candle is included. Dates without enough earlier data have an empty value and are skipped in regressions.

### Import a dataset

A dataset is a list of dates with one number each, such as an interest rate or an economic index.

1. Open a folder.
2. Press `d` and choose **Import**.
3. Enter the full path to a [dataset CSV](#dataset-csv-format). `~` isn't expanded here.

Candles saves a cleaned copy in `data/` and leaves your original alone. Importing the same file again creates a second copy with a suffix such as `_02`, so to update a dataset, delete the old copy first.

### Get a dataset from the AI agent

The agent is an AI that searches the web, downloads files and writes its own scripts to build a dataset from your description. It uses your Mistral API key (Vibe and Studio keys both work), and its usage may be billed or count against your plan.

**Add a key:**

1. Press `d` and choose **Agent key**.
2. If you already have keys, choose **Add a key**.
3. Give it a name, enter the key, then choose an AI model from the list.

The new key becomes the active one. You can store up to 32 keys, and each remembers its own AI model. To switch, choose a key from the same menu, where `*` marks the active one.

**Request a dataset:**

1. Open a folder.
2. Press `d` and choose **Agent**.
3. Describe what you want and press `Enter`, for example `US 10-year treasury yield, daily, since 2015`.
4. Wait while the bottom line shows what the agent is doing. Chart keys don't work during this time, and `Esc` or `Ctrl+C` cancels.
5. A box shows the agent's description, followed by the row count and date range that Candles measured from the file. Compare them to catch a dataset that covers less than you asked for.
6. Edit the name and press `Enter` to save, or press `Esc` and confirm to discard it. If the agent couldn't find the data, the box gives its reason instead.

![The Dataset ready box, showing the agent's description, the measured row count and date range, and a prompt for the file name](docs/images/agent-dataset-ready.png)

The dataset lands in `data/<name>.csv`, ready for regressions. Beside it, `<name>.sources.txt` records your request, the AI model, the sources it named, and every command and search it ran.

> **Check the numbers before relying on them.** Candles can verify that the file is valid and what it covers, but not where the numbers came from. The description and sources are the AI model's own statements, so read the commands in `.sources.txt` when a number matters.

> **Your API keys are not encrypted.** They are stored in `~/.config/candles/agent_keys.conf` with permissions that keep out other users. Any program running under your account can still read them, including AI coding tools. Keep that file out of backups and repositories you don't fully control, and use keys you can revoke.

**Other settings:**

- **Change AI model:** press `d` and choose **Agent model**. The list comes live from Mistral and shows only models that can use tools.
- **Change how hard it thinks:** press `d` and choose **Agent reasoning**. The level is remembered for each key and AI model, and **Model default** sends no setting. Models without reasoning support say so.
- **Limit long runs:** a request stops after `agent_max_steps` turns (264 by default). There is no time limit, and long runs can use many tokens.

See [how the agent is contained](#how-the-dataset-agent-is-contained) for what it can and can't reach.

### Build a regression graph

A regression graph plots one series against another and fits a curve through them. Press `g` and choose **Generate regression**. You need an open folder with at least one stock, even if the graph only uses datasets. The form remembers your choices.

Work through the form in four steps. [Regression form options](#regression-form-options) lists every row.

**1. Choose what to compare.** Set **Explanatory / y** to what you want to explain and **Regressor / x** to what might explain it. Each can be a stock's daily close, a dataset, or Time, though not both Time. Despite the menu's wording, y is the outcome and x is the explanatory side.

**2. Choose values or changes.** By default each axis uses the raw value. To compare movements, turn on **y as change** or **x as change** and set:

- **Direction:** forward looks ahead from each date, and backward looks behind it.
- **Sampling:** closest point uses the next or previous row, and change period looks a set number of calendar days away.
- **Type:** percentage, absolute difference, or log return.

See [how changes are calculated](#how-changes-are-calculated) for the exact rules.

**3. Choose which dates to use.** Candles pairs the two series by date.

- If one side is a stock and the other side has weekend or holiday dates, turn on **stocks use previous close on missing dates**.
- If you are using long returns, set **Point sampling** to a minimum distance or to one point per month or year. Otherwise each day starts a return that overlaps the next day's.

**4. Choose the regression model.** Either way, start with a low degree.

- **To fit one specific curve,** set the polynomial degree and turn on **fit exactly this degree**. Degree 1 is a straight line.
- **To compare candidates,** set a maximum degree of 2 or more and leave that option off. Candles offers up to ten models, best first, and you pick one with `Enter`. If it reports `No models with Cp < p found`, see [choosing a model](#choosing-a-model).

Then choose **Generate regression**. The graph isn't saved until you [save it](#save-and-reopen-a-graph).

### Common regression setups

Leave other rows at their defaults. For each setup, either turn on **fit exactly this degree** with degree 1, or set a higher maximum degree to compare candidates.

**A stock's trend over time**

| Row | Setting |
| --- | --- |
| y | The stock |
| x | Time |

**A stock's yearly return over time**

| Row | Setting |
| --- | --- |
| y | The stock, as a change: forward, change period, percentage, 360 days |
| x | Time |
| Point sampling | First eligible date each year |

**Whether a dataset's latest move comes before a stock's next-month return**

| Row | Setting |
| --- | --- |
| y | The stock, as a change: forward, change period, percentage, 30 days |
| x | The dataset, as a change: backward, closest point, absolute |
| Exclude x changes equal to 0 | On, if the dataset repeats a value between updates |

**Two stocks' daily moves**

| Row | Setting |
| --- | --- |
| y and x | One stock each, as a change: backward, closest point, percentage |
| Stocks use previous close on missing dates | On, if the two markets have different holidays |

A pattern in any of these shows association over the dates used. It doesn't show cause, or that the pattern will continue.

### Explore a graph

Dots show your observations, and they shift in color where many overlap. The line is the fitted curve. Pan and zoom with the [same keys as the chart](#keyboard). Left-click to read coordinates on the scales, and right-click to clear them.

| To see | Press | Then |
| --- | --- | --- |
| The equation, estimates and significance tests | `p` | `j`/`k` and `H`/`L` scroll the panel |
| The settings used to create the graph | `i` | `j`/`k` and `H`/`L` scroll the panel |
| Show or hide the fitted curve | `r` | |
| Confidence bands for the fitted curve | `b` | Enter a level such as `95`. Press `b` again to remove them |
| The spread of y at one x value | `e` | See below |
| Residual diagnostics | `h` | See below |

**The spread of y at one x value.** Press `e`, then type an x value or click the plot, and press `Enter`. On a Time axis you can type a date as `YYYY-MM-DD`. A new page shows:

- A red line at the expected y for that x, with its value in the header.
- A histogram of the observed y values whose x is close to yours. It needs at least three observations.

On this page, press `m` to change how close "nearby" means, as a percentage of x (1% by default). Press `p` and enter a level to add a prediction interval for a single new observation. `Esc` returns to the graph.

![The spread of INTC at one AMD value: a histogram of nearby observations, a red line at the expected value, and yellow 95% prediction limits](docs/images/y-at-one-x.png)

**Residual diagnostics.** Press `h` to see how far each observation falls from the fit. If the model suits the data, the dots look like patternless noise around zero and the histogram follows its normal curve. The header reports the residual variance, lag-1 autocorrelation and a Shapiro–Wilk normality test.

| Key | Action |
| --- | --- |
| `t` | Switch the plot's x axis between observation order and the graph's x values |
| `n` | Show or hide the histogram |
| `j` | Switch which panel the arrows and zoom keys control |
| `k` | Show or hide the focused panel's reference line |

![Residuals around a zero line, with a histogram and its normal curve below](docs/images/residuals.png)

Everything here also works on saved graphs. [Statistics details](#statistics-details) explains what each number means.

### Save and reopen a graph

**Save:** press `s` in a graph, edit the suggested name and press `Enter`. The name describes the settings, as in `SPY_TIME__y-close-level__x-time__exact__max1-fit1_01.graph`. Enter a name without a folder. Graphs go in `graphs/` inside the current folder, and an existing name is refused so you can't overwrite a graph.

**Reopen:** press `g` and choose **Open graph**.

A saved graph is a snapshot of its points and fitted model. It won't change when your CSV files do, so generate a new one to include new data.

### Reset or isolate your settings

- **Reset one file:** quit Candles and rename the file in `~/.config/candles/`. Candles creates a new one as needed.
- **Try Candles without touching your setup:** start it with a temporary home. Every copy of Candles on your account otherwise shares the same settings.

  ```sh
  HOME="$(mktemp -d)" ./candles
  ```

### Troubleshoot

**Terminal and display**

| Problem | What to do |
| --- | --- |
| `needs an interactive terminal` | Run Candles directly in a terminal, without pipes or redirection. |
| `Terminal too small` | Enlarge the window to at least 60 columns by 10 rows. Graphs and residuals need more. In residuals, `n` hides the histogram to save room. |
| Missing or broken characters | Use a font with Unicode block, box and Braille characters. |
| Wrong colors | Use a terminal with 24-bit color. |
| Clicks select text | Your terminal is keeping the mouse for itself. Check its mouse reporting setting. |
| A shortcut is missing from the footer | The footer only shows what fits. See the [keyboard reference](#keyboard). |

**Stock files and downloads**

| Problem | What to do |
| --- | --- |
| `no valid rows` | Check that columns follow the order `date,open,close,high,low`. See [stock CSV format](#stock-csv-format). |
| `No volume in this file` | Add volume as the sixth column. |
| Indicators don't appear at first | They need enough candles in the current period. |
| `cannot run ...` | Check the `python` path in `settings.conf`. |
| `yfinance is not installed` | Install it in the Python that `python` points to. |
| `can't open file` | Keep `grabber.py` and `dataset_agent.py` beside the program, or set their paths in [settings](#settings). |
| Unknown ticker, network error or request limit | Check the ticker and connection, and try again later if Yahoo is limiting requests. |
| The live price label disappears | It is outside the visible scale, or there are no trades today. Press `v` to zoom out. |

**Dataset agent**

| Problem | What to do |
| --- | --- |
| `needs the Linux Landlock sandbox` | Update your kernel, or enable Landlock in its `lsm=` boot setting. The agent won't run without it. |
| A key or AI model is refused | Check **Agent key**, or choose another in **Agent model**. |
| `agent_keys.conf has an invalid line` | The file was edited by hand. Fix or remove that line. |
| `used all its ... steps` | Raise `agent_max_steps` in settings, or narrow the request. |

**Regressions**

| Problem | What to do |
| --- | --- |
| `Choose a folder with stock CSV files first` | Open a folder with at least one stock. |
| No datasets to choose | Import one with `d`. Datasets belong to the current folder. |
| `No saved graphs` | Graphs belong to the `graphs/` folder of the current folder. |
| `Not enough matching observations` | Fewer than four usable pairs remain. See the checklist below. |
| `No models with Cp < p found` | Turn on **fit exactly this degree**, or raise the maximum degree. See [choosing a model](#choosing-a-model). |
| `Cannot fit requested degree` or `Cannot fit full model` | Lower the degree, and check that x varies and that there are enough pairs. |
| `Full model has no residual variance` | The fit is perfect or has too few points to compare models. Use **fit exactly this degree**, or lower the degree. |
| A saved graph ignores new data | Saved graphs are snapshots. Generate a new one. |

If you get `Not enough matching observations`, check whether:

1. The two series overlap in time and share exact dates.
2. Each change can reach an endpoint inside the data.
3. A percentage change starts from zero, which excludes that pair.
4. A zero-change filter removes most of the rows.
5. Point sampling leaves too few dates.
6. **log x** or **log y** removes zero or negative values.

## Reference

### Keyboard

Keys are lowercase unless shown otherwise, and many do different things on different screens.

| Key | Stock chart | Regression graph | Residuals | Y at one x |
| --- | --- | --- | --- | --- |
| Arrows | Pan | Pan | Pan focused panel | Pan |
| `z` / `x` | Wider / narrower candles | Zoom x in / out | Zoom x in / out | Zoom y values in / out |
| `c` / `v` | Zoom price in / out | Zoom y in / out | Zoom y in / out | Zoom density in / out |
| `b` | Bollinger bands | Confidence bands | | |
| `d` | Data menu | | | |
| `e` | | Y at one x | | |
| `f` | Open folder | | | |
| `g` | Graph menu | | | |
| `h` | Measure | Residuals | | |
| `H` / `L` | | Scroll open panel sideways | | |
| `i` | | Creation settings | | |
| `j` | Choose strategy | Scroll open panel down | Switch focus | |
| `k` | Volume | Scroll open panel up | Reference line | |
| `l` | Live mode | | | |
| `m` | | | | Observation window |
| `n` | | | Histogram | |
| `p` | Candle period | Equation and tests | | Prediction interval |
| `q` | Quit | Back | Back | Back |
| `r` | RSI | Fitted curve | | |
| `s` | Choose stock | Save | | |
| `t` | | | Residual x axis | |
| Left-click | Inspect candle | Read coordinates | Read coordinates | Read coordinates |
| Right-click | Clear | Clear | Clear | Clear |
| `Esc` | Cancel measurement | Back | Back | Back |
| `Ctrl+C` | Quit | Back | Back | Back |

**In menus and prompts:**

| Where | Keys |
| --- | --- |
| Menus | `↑`/`↓` or `k`/`j` to move (the list wraps), `Enter` to select, `Esc` or `q` to go back. `[o]` means on, `[ ]` means off, and gray rows are unavailable. |
| Search lists (stocks, datasets, graphs, AI models) | Type the start of a name to filter, `↑`/`↓` to move, `Enter` to select, `Esc` to cancel. Typing shows capitals and matches any case. |
| Text prompts | `←`/`→` to move, `Ctrl+A`/`Ctrl+E` for start/end, `Backspace` to delete, `Enter` to confirm, `Esc` to cancel. |

### Regression form options

Each row applies to the y or x axis where noted.

| Option | Choices | Default | What it does |
| --- | --- | --- | --- |
| Explanatory / y | Time, Stock, Data | | The outcome being explained |
| Regressor / x | Time, Stock, Data | | The value used to explain y |
| Point sampling | All eligible dates, minimum day distance, first eligible date each month, first eligible date each year | All | Thins out the dates used. An eligible date is one with valid values on both axes |
| Minimum sample distance | 1–3650 days | 1 | The gap for minimum-distance sampling |
| y/x as change | On, off | Off | Uses the change instead of the raw value |
| y/x calculate changes using | All observations, sampled points | All | Whether a change uses the full series or only the sampled dates |
| y/x change direction | Forward, backward | y forward, x backward | Whether the change starts or ends on the date |
| y/x change sampling | Closest point, change period | y change period, x closest point | Whether the other end is the adjacent row or a set distance away |
| y/x change type | Percentage, absolute, log return (%) | Percentage | How the change is expressed |
| Exclude y/x changes equal to 0 | On, off | Off | Drops pairs where that change is exactly zero |
| y/x change period | 1–3650 calendar days | 1 | The distance for change-period sampling |
| Stocks use previous close on missing dates | On, off | Off | Fills a stock's missing date with its latest earlier close |
| log y, log x | On, off | Off | Fits the natural log of the raw value. Unavailable with changes and shifted families |
| Maximum / Chosen polynomial degree | 0–25 | 1 | The highest power of x in the model |
| Fit exactly this degree | On, off | Off | Fits only this degree instead of comparing candidates |
| Significance alpha | Between 0 and 1, or empty | Empty | The p-value cutoff, such as `0.05`, used to color tests and to remove terms |
| Remove insignificant intermediate terms | On, off | Off | With exact degree and an alpha set, repeatedly drops the weakest lower power that fails the cutoff |
| Model family | Polynomial, shifted exponential, shifted logarithmic | Polynomial | The shape of the fitted curve |
| Standardize polynomial input | On, off | On | Centers and scales x before fitting, which keeps high degrees stable |

A number outside its allowed range keeps the previous value.

### Folder layout

```text
stock-data/
├── SPY.csv              one stock; the filename is the ticker
├── AAPL.csv
├── data/
│   ├── my_series.csv              a dataset
│   └── my_series.sources.txt      how the agent built it
└── graphs/
    └── saved_graph.graph
```

Only CSV files directly inside the folder count as stocks. Settings live separately:

| File in `~/.config/candles/` | Holds |
| --- | --- |
| `settings.conf` | Colors, indicator settings, helper paths, last folder and stock |
| `views.conf` | Each ticker's zoom, position, period and indicators |
| `graphs.conf` | The last regression form |
| `strategy.conf` | The strategy shown when you click a candle |
| `agent_keys.conf` | Agent API keys, active key, AI models and reasoning levels. Not encrypted |

Candles finds these through `$HOME`. It saves your choices as you make them, and a new ticker starts with daily candles and no indicators.

### Stock CSV format

Columns are read by position, and any header is ignored.

```csv
date,open,close,max,min,volume
2025-01-02,100.00,102.00,103.00,99.00,1200000
2025-01-03,102.00,101.00,104.00,100.00,1500000
```

> **Check the column order.** Candles uses `date,open,close,high,low`, which differs from the more common `date,open,high,low,close`. Files in the other order will load with wrong prices.

| Column | Contains | Required |
| --- | --- | --- |
| 1 | Date as `YYYY-MM-DD` | Yes |
| 2 | Open | Yes |
| 3 | Close | Yes |
| 4 | High | Yes |
| 5 | Low | Yes |
| 6 | Volume | No |

- Separate columns with commas, semicolons or tabs. With semicolons or tabs you can use decimal commas.
- Extra columns are ignored, rows can be in any order, and quoted values are accepted.
- Rows that can't be read are skipped without warning, so keep to one row per date with real calendar dates.
- High and low are widened if needed to include the open and close.

### Dataset CSV format

```csv
date,value
2025-01-02,4.25
2025-01-03,4.50
```

Each row is a `YYYY-MM-DD` date, a comma, and one number with a decimal point. Other separators don't work here. Rows that can't be read are skipped without warning, so keep to one row per date.

### Strategies

Each strategy gives every candle a value. **Value** is empty or `n/a` until the indicators have enough earlier candles.

| Strategy | Value | Meaning | Generated file in `data/` |
| --- | --- | --- | --- |
| Classic swing strategy | −1 to +1 | Weighted mix of RSI, volume, Bollinger and candle shape, explained below | `STOCK_classic_swing_strategy.csv` |
| Classic swing strategy 2 | 0 or 1 | 1 when all four conditions below hold | `STOCK_classic_swing_strategy2.csv` |
| Classic swing strategy 3 | 0 or 1 | 1 when at least three of the four conditions hold | `STOCK_classic_swing_strategy3.csv` |
| 3green | 0 or 1 | 1 for a strong green candle at the lower band (see below) | `STOCK_3green.csv` |
| bb_strat | −1 to +1 | The classic score when the candle touches a Bollinger band, otherwise 0 | `STOCK_bb_strat.csv` |

**Conditions for strategies 2 and 3:**

1. Volume is at least its moving average.
2. The candle is green, its upper wick is under 10% of its range, and its lower wick is at least 30% of its range.
3. Its low touches or crosses the lower Bollinger band.
4. RSI is 5 or lower.

**Conditions for 3green,** all required:

1. The open is at or below the lower band, or at least 25% of the candle's range is below that band.
2. Volume is above its moving average.
3. The candle is green, with an upper wick of at most 20% of its range.

<details>
<summary>How the classic score is calculated</summary>

The score is the weighted average of four components, each between −1 and +1. It uses the settings below and the configured indicator lengths. No later candles are used.

| Component | Calculation |
| --- | --- |
| RSI | +1 at or below the lower limit, −1 at or above the upper limit, otherwise 0 |
| Volume | 0 below the average. Otherwise a size from `swing_volume_base` at the average up to 1 at twice the average, multiplied by the close's position in the range (+1 at the high, −1 at the low) |
| Bollinger | `(middle band − open) / half band width`, limited to −1 and +1 |
| Candle | Signed by the candle's direction. Grows as the close nears its extreme and as the opposite wick lengthens |

The candle component uses two factors:

- The closing-side factor falls from 1 to 0 as that wick reaches `swing_close_body_tolerance` times the body.
- The opposite-wick factor is `0.5 + 0.5*q/(1+q)`, where `q` is the wick's length divided by the body's.

There is one reversal case. A red candle with no upper wick and a lower wick at least as long as its body scores positive, and the mirror case for green scores negative. Its size is `0.75 * (1 - 1/(1 + wick/body))`.

</details>

### Settings

Edit `~/.config/candles/settings.conf` and restart Candles. Invalid values are ignored and the default is used. Lines starting with `#` or `;` are comments.

| Setting | Default | Allowed | Purpose |
| --- | --- | --- | --- |
| `python` | `python3` from `PATH` | Path | The Python that runs the helpers |
| `grabber` | Beside the program | Path | The download helper |
| `dataset_agent` | Beside the program | Path | The agent helper |
| `agent_max_steps` | 264 | 1 or more | AI model turns per agent request |
| `volume_ma_len` | 20 | 1–5000 | Volume moving average length |
| `bb_len` | 20 | 1–5000 | Bollinger band length |
| `bb_std` | 2 | Above 0, up to 100 | Bollinger width in standard deviations |
| `rsi_len` | 3 | 1–5000 | RSI length |
| `rsi_upper` | 97 | 0–100 | RSI upper limit |
| `rsi_lower` | 3 | 0–100 | RSI lower limit. Keep it below the upper limit |
| `swing_rsi_weight` | 0.25 | 0–1 | Classic score: RSI weight |
| `swing_volume_weight` | 0.25 | 0–1 | Classic score: volume weight |
| `swing_bollinger_weight` | 0.25 | 0–1 | Classic score: Bollinger weight |
| `swing_candle_weight` | 0.25 | 0–1 | Classic score: candle weight |
| `swing_volume_base` | 0.2 | 0–1 | Classic score: volume size at the average |
| `swing_close_body_tolerance` | 0.3 | Above 0, up to 1 | Classic score: closing-wick tolerance |

Weights are scaled by their total, and if they are all zero the classic score is unavailable. The file may also contain `swing_wick_ratio`, which has no effect. Candles manages `folder` and `stock` itself.

<details>
<summary>Colors</summary>

Write colors as six hexadecimal digits, with or without a leading `#`.

| Setting | Default | Used for |
| --- | --- | --- |
| `up` | `#26a69a` | Rising candles, fitted curves, reference lines |
| `down` | `#ef5350` | Falling candles, messages, confidence bands, mean line |
| `background` | `#131722` | Background |
| `text` | `#d1d4dc` | Main text |
| `muted` | `#787b86` | Labels and hints |
| `border` | `#363a45` | Boxes and RSI limit lines |
| `bollinger` | `#5b8def` | Bollinger bands, graph dots, histograms, active graph shortcuts |
| `volume_ma` | `#ff9800` | Volume moving average |
| `rsi` | `#b39ddb` | RSI |
| `rsi_hit` | `#ff4081` | RSI beyond a limit |
| `crosshair` | `#ffeb3b` | Clicked values and prediction limits |
| `market` | `#ff9800` | Market status notes |

</details>

## Explanation

### How changes are calculated

For each date `d`, a change compares the value on `d` with one other value in the same series.

| Direction | Percentage | Absolute | Log return (%) |
| --- | --- | --- | --- |
| Forward | `(next / V(d) − 1) × 100` | `next − V(d)` | `100 × ln(next / V(d))` |
| Backward | `(V(d) / previous − 1) × 100` | `V(d) − previous` | `100 × ln(V(d) / previous)` |

Results are in percentage units, so `2.5` means +2.5%. An absolute change keeps its sign: a move from 5 to 8 is +3, and from 8 to 5 is −3. The same moves are +60% and −37.5% as percentages.

A pair is dropped when its change can't be calculated. That happens when a percentage starts from zero, when a log return has a zero or negative value at either end, or when the other end falls outside the data.

**Closest point** uses the adjacent row in that series, however far away it is.

**Change period** uses a target date:

- Forward uses the first row on or after `d + period`.
- Backward uses the last row on or before `d − period`.

Periods count calendar days. A one-day forward change on a Friday therefore compares Friday's close with Monday's. When data is missing, the real gap can be longer than the period.

Log return differs from the **log x** and **log y** options, which apply to raw values and change how the model is fitted.

### How dates are matched

Stock values are always daily closes from the CSV file. The chart's candle period and today's live candle don't affect regressions.

When neither axis is Time, both series need a row on the same date. **Stocks use previous close on missing dates** relaxes this for stocks only, and never looks ahead:

- With a stock and a dataset, the dataset's dates are used, so a weekend row pairs with the stock's Friday close.
- With two stocks, dates from both calendars are used.
- A dataset still needs its own row on each date.

Once a date is paired, each change is calculated from its own full series. Its other end doesn't need a match in the other series.

**Point sampling** thins out the dates after pairing. "First eligible date each month" means the first date with valid values on both axes, which may not be the 1st. A long return calculated every day creates many overlapping windows, and these aren't independent observations. Sampling avoids that without changing the return's length.

With **calculate changes using: sampled points**, Candles picks the dates first and calculates changes only between those dates. A date whose change turns out to be invalid is then dropped and isn't replaced by a later date in that month or year.

### Regression model families

**Polynomial** is the default:

```text
y = a0 + a1*x + a2*x^2 + ... + ad*x^d
```

**log x** fits and plots `ln(x)`. **log y** fits `ln(y)` and draws the result on the original y scale. Both drop rows with zero or negative values.

**Shifted families** suit curved relationships and work with zero and negative values. `P(z)` is the polynomial, and degree 1 gives the usual curve.

- **Shifted exponential:** `y = c ± exp(P(z))`, with the offset `c` and the sign fitted from the data.
- **Shifted logarithmic:** `y = P(z)` with `z` based on `ln(x − d)`. The shift `d` is fitted below the smallest x, and the curve doesn't exist at or below `d`.

These are fitted by repeated approximation from several starting points. They can settle on a poor fit, especially at high degrees, and their tests and intervals are approximate. See [NIST's guidance on nonlinear least squares](https://www.itl.nist.gov/div898/handbook/pmd/section1/pmd142.htm).

### Choosing a model

With **fit exactly this degree** on, Candles fits that degree and opens the graph. If you also set an alpha and turn on term removal, it repeatedly removes the weakest lower power that fails the cutoff. The intercept and highest power always stay.

With it off, Candles searches for you:

1. It fits the full model at your maximum degree, as a baseline.
2. It tries every combination of lower powers at each degree up to the maximum. Each one keeps the intercept and its highest power.
3. It keeps candidates that pass the Mallows' Cp test, `Cp < p`, where `p` is the model's number of parameters.
4. It lists up to ten by AIC, lowest first. Each row shows the AIC, its gap from the best, `p` and the adjusted R².

Open a candidate and press `p` to see its exact terms, since candidates can have similar numbers.

**Why you might see `No models with Cp < p found`.** The full baseline model has `Cp = p` by definition, so it can't pass the test. A maximum degree of 1 therefore normally finds nothing, since the straight line is the only candidate. Higher degrees can also find nothing when every simpler model fits clearly worse than the baseline. That doesn't mean the series are unrelated. To fit a specific model anyway, turn on **fit exactly this degree**.

**Start with low degrees.** The number of combinations roughly doubles with each degree, so high degrees can take a long time and a lot of memory. High degrees can also become numerically unreliable.

Alpha doesn't filter the search. There it only colors the p-values in the graph, even though the creation settings may describe it as trimming terms.

<details>
<summary>The selection formulas</summary>

```text
AIC = n × ln(SSE / n) + 2p
Cp  = SSE / σ²_full − (n − 2p)
```

`SSE` is the sum of squared errors and `σ²_full` is the full model's residual variance. For log-y polynomials, SSE is measured in log-y space. A fitted shift counts as one extra parameter.

Both are rules of thumb for comparing fits on the same data, and neither tests how well a model predicts new data.

**Known issue:** for the shifted families, the search currently calculates SSE from the polynomial part alone. Their AIC and Cp values and their order in the list aren't reliable. Use **fit exactly this degree** to fit them, and compare by adjusted R² and residuals. Plain polynomials aren't affected.

</details>

### Statistics details

These sections explain the numbers in the graph viewer. Tests are exploratory, since model selection uses the same data they are calculated from.

<details>
<summary>Coefficient tests (<code>p</code>)</summary>

The panel shows the equation, estimates, standard errors, t statistics and p-values. Polynomials use ordinary least squares standard errors with no Newey–West correction, and shifted families use approximate tests.

- **Coefficients refer to `z`.** With standardization on, `z = (x − mean) / scale`, and the panel prints both numbers. Turning standardization off changes the coefficients and intercept tests but not the shape of a full polynomial.
- **Removed terms** are marked in the table and left out of the equation.
- **Colors:** with an alpha set, p-values at or below it are green and those above it are red. A saved graph keeps its own alpha.
- **Overall F test:** tests whether all retained slopes are zero together. Polynomials only.
- **Log y:** the equation and tests describe `ln(y)`.

</details>

<details>
<summary>Confidence bands (<code>b</code>)</summary>

The bands show the likely range of the average y at each x, one x at a time, over the observed x range. They assume the chosen model is right, and they don't account for model selection or dependence between residuals.

- **Polynomials:** `fitted mean ± t × sqrt(v' Cov(beta) v)`. See [NIST's mean-response intervals](https://www.itl.nist.gov/div898/handbook/pmd/section5/pmd511.htm).
- **Shifted families:** approximate intervals that include uncertainty in the shift.
- **Log y:** bands estimate the mean on the original scale using a [modified Cox approximation](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/conflimi.htm). The drawn curve `exp(eta)` estimates the median instead, so the bands can sit off-center from it.

The graph's zoom stays the same when you turn bands on, so zoom out if they run off the screen.

</details>

<details>
<summary>Y at one x and prediction intervals (<code>e</code>, then <code>p</code>)</summary>

Enter x in the graph's own units, which means log values on a log-x axis. The mean and standard deviation come from the fitted model, and only the histogram depends on the nearby window. At x = 0 the window is a percentage of the full x range.

The histogram's total area is 1, including bars outside the current view.

A prediction interval covers one new observation, so it is wider than a confidence band.

- **Polynomials:** `fitted mean ± t × sqrt(sigma2 + v' Cov(beta) v)`. See [NIST's prediction intervals](https://www.itl.nist.gov/div898/handbook/pmd/section5/pmd512.htm).
- **Shifted families:** approximate, with the same treatment of the shift as confidence bands.
- **Log y:** calculated on the log scale and converted back, so the limits are positive and usually uneven. The mean uses the lognormal formula, so the line matches the confidence bands.

</details>

<details>
<summary>Residual diagnostics (<code>h</code>)</summary>

Residuals are observed y minus fitted y. For log-y models they are measured in log space.

- **`sigma2`** is the residual sum of squares divided by the residual degrees of freedom. It sets the normal curve.
- **Lag-1 autocorrelation** compares each residual with the previous one. A value far from 0 means errors are related over time, which makes standard errors too optimistic. Adjacent rows aren't always adjacent calendar days.
- **Shapiro–Wilk** tests whether residuals look normally distributed. Above 5,000 observations, only W is shown. The method is credited in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

On a saved graph, the observation-order axis shows row numbers and leaves out calendar spacing.

</details>

### How the dataset agent is contained

The agent's commands run in a temporary folder that is deleted afterwards. The Linux kernel's Landlock feature confines them:

- They can write only inside that folder.
- They can read the system's programs and libraries, and nothing else. Your home folder, your keys and your installed Python packages are out of reach.
- Candles checks the confinement before every run, and refuses to run the agent if it doesn't hold.

Your API key goes only to Mistral, as a request header. It never reaches the AI model, command lines or the sites the agent downloads from, and API calls refuse redirects so that the key can't be passed elsewhere.

Two risks remain:

- **Network access is open.** Commands can reach any address, including services on your own machine and local network.
- **Web pages can influence the agent.** A malicious page could affect the commands it writes. The sandbox limits what those commands can touch, but anything they download or calculate could still end up in the dataset.

The agent is told to use real sources and to say so if you ask it to estimate or invent data. It works best with public files and no logins.

### Limitations

- **Datasets are dates and numbers only.** Candles doesn't know a value's time of day, unit or later revisions, so check that a dataset's timing makes sense for your comparison.
- **Duplicate dates aren't resolved,** and dates are only checked for their format.
- **Saved graphs can't be fully reproduced.** They keep points, the model and a description, but not their sample dates or source data.
- **Graphs describe the data you fit.** They don't establish cause, and there is no separate test on held-back data.
- **Live prices depend on Yahoo Finance,** and today's intraday data isn't archived.
- **The agent builds one series per request,** and relies on what is publicly downloadable.
- **Shifted-family searches rank candidates unreliably.** See [the selection formulas](#choosing-a-model).

## Development

```sh
make check            # all tests; needs only a compiler, make and Python 3
make check-sanitize   # C tests with address and undefined-behavior checks
make clean
```

The tests run offline and don't touch your settings or data. GitHub Actions runs them with GCC and Clang on every push and pull request.

| Document | Covers |
| --- | --- |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Design notes, known weak spots, test coverage and manual checks |
| [CHANGES.md](CHANGES.md) | Changelog |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Third-party attributions |

`grabber.py` also runs on its own, which helps when debugging downloads: `python3 grabber.py history TICKER [LAST_DATE]` or `python3 grabber.py live TICKER`. To point the agent at a test server, set `CANDLES_MISTRAL_API_BASE` to an `https` or local address.

## License

MIT. See [LICENSE](LICENSE).
