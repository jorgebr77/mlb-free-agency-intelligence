# MLB Free Agency Intelligence

Which free-agent hitter would add the most wins over a club’s current starter, and what is that upgrade worth? This Python project forecasts hitter WAR, compares signing combinations under a shared annual budget, and generates a club-specific signing memo. WAR means wins above replacement. The planner measures the difference between two players’ forecasts.

## Try the roster decision

Open [the interactive planner](index.html) locally in a browser. The public demo uses four fictional players and illustrative prices. Every club starts with all slots outside comparison.

1. Choose any club. Set the annual budget to **$8M**, select **Base**, assign **Alex Vale at SS** and **Rowan Hill at LF**, and leave the other slots outside comparison.
2. The planner recommends **Casey North at SS** for **$8M**, adding **1.50 projected WAR**. Jules West would add 1.00 at LF for $6M. Signing both would cost $14M. Raise the budget to $14M and the recommendation changes to both signings for 2.50 added WAR.
3. Return to $8M and switch to **Downside**. North’s stressed price rises to $10M. West fits the budget at $8M and projects to add 0.22 WAR at LF.
4. Compare **SS** at **$10M per added win**. North adds 2.80 WAR across the two contract seasons, supporting an offer ceiling of $28M against a $16M estimate. The four-year comparison returns the job to Vale after the contract ends. The strategy memo explains why this base-price contract assessment can differ from the downside lineup decision.

## Historical performance

The year-one model combines a forecast of WAR conditional on a batting record with the estimated probability of recording one. Each historical forecast uses earlier seasons for fitting. The benchmark carries forward the hitter’s last WAR.

| Target season | Forecast upgrades of at least 1 WAR that finished ahead | Prior-WAR upgrades that finished ahead | Mean absolute WAR-gap error on identical matchups, model / benchmark |
|---|---:|---:|---:|
| 2026 | 127 / 183 (69.4%) | 209 / 359 (58.2%) | 1.50 / 1.84 |
| 2025 | 120 / 174 (69.0%) | 180 / 375 (48.0%) | 1.40 / 1.77 |

Each method recommends its own subset. Average gap error uses every matchup. This retrospective uses samples of eventual signings and prior-year starter estimates. Players recur across clubs, and 2026 outcomes informed earlier model comparisons. Missing batting records receive zero WAR in the main scenario. For 2026 matchups with both records present, the model’s hit rate was 65.3%. The test evaluates player comparisons. Contract affordability and realized team wins are separate questions. See [methodology](docs/17_upgrade_backtest.md) and [full summary](docs/upgrade_summary.csv).

## Reproduce the research snapshot

The demo opens offline without installing Python. The full research workflow requires Python 3.12 and the nine project snapshot CSVs. Extract the private input bundle into this directory so the files sit directly under data/raw. Raw exports and player-level results stay local.

From the project root on Windows:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/rebuild.py
```

On macOS or Linux:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/rebuild.py
```

The rebuild processes the raw exports, executes notebooks 01–16 in numerical order, reruns step 17, and writes the real-data planner to `reports/mlb-roster-planner.html`. Open that file to use the November 17, 2026 snapshot. Use Export all team plans to transfer your saved selections between computers.

| Inputs in data/raw | Purpose |
|---|---|
| fangraphs_batting_2015_2026.csv | Original batting and WAR export |
| fangraphs-leaderboards(3).csv | Expanded hitting features including plate discipline |
| Fielding-Leaderboards.csv | Fielding appearances and defensive position eligibility |
| fangraphs_primary_dh_2015_2026(1).csv and fangraphs_non_pitchers_2015_2026.csv | FanGraphs primary DH and non-pitcher cohorts |
| free_agent_hitters_2026-11-17.csv | Dated market snapshot |
| contract_estimates_2027.csv and supplemental_contract_2027.csv | Contract assumptions |
| historical_hitter_signings.csv | Sample of historical major-league signings |

## Repository guide

- **Notebooks 01–09** prepare player-seasons, test WAR baselines and features, model participation, and produce year-one forecasts.
- **Notebooks 10–13** join the free-agent pool, forecast later seasons, and estimate contract costs.
- **Notebooks 14–16** compare positional upgrades, shared-budget packages, and a historical Seattle planning example. Saved examples in the notebooks are separate from the interactive planner’s blank starting rosters.
- **scripts/backtest_roster_upgrades.py** evaluates historical alternatives. **scripts/build_planner.py** builds the offline real-data app from local reports.

The public entry point is the root index.html. To serve the demo with GitHub Pages, select the repository’s main branch and root directory as the publishing source.
