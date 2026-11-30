"""Step 17. Run from any directory after project steps 09 and 13."""
from pathlib import Path
import pandas as pd

root = Path(__file__).resolve().parents[1]
reports = root / "reports"
forecast = pd.read_csv(reports / "war_combined_backtest.csv")
history = pd.read_csv(root / "data/processed/non_pitcher_war_candidates.csv")
signings = pd.read_csv(reports / "contract_training_audit.csv")
positions = set("C 1B 2B 3B SS LF CF RF DH".split())
rows, coverage = [], []
for year in [2026, 2025]:
    season = forecast.loc[forecast.TargetSeason.eq(year)].merge(
        history[["PlayerId", "Season", "Team", "PrimaryDefensivePosition", "FanGraphsPrimaryDH"]],
        on=["PlayerId", "Season"], validate="one_to_one", how="left", indicator=True)
    assert season._merge.eq("both").all() and season.Season.eq(year - 1).all()
    season["Position"] = season.PrimaryDefensivePosition.mask(season.FanGraphsPrimaryDH, "DH")
    listed = signings.loc[signings.Class.eq(year)]
    market = season[season.PlayerId.isin(listed.PlayerId) & season.Position.isin(positions)]
    # Choose comparison starters without using next-year WAR or playing time.
    internal = season[~season.PlayerId.isin(listed.PlayerId) & season.Position.isin(positions)
                      & season.Team.str.fullmatch("[A-Z]{2,3}", na=False)]
    starters = internal.sort_values(["PA", "PlayerId"], ascending=[False, True]).drop_duplicates(["Team", "Position"])
    coverage.append(dict(year=year, listed=len(listed), eligible_signings=len(market),
                         comparison_starters=len(starters), absent_signings=market.WAR_next.isna().sum(),
                         absent_starters=starters.WAR_next.isna().sum()))
    pairs = starters.merge(market, on="Position", suffixes=("_internal", "_fa"))
    result = pairs[["Team_internal","Position","PlayerId_internal","Name_internal","PlayerId_fa","Name_fa"]].copy()
    result["year"] = year
    result["both_recorded"] = pairs.WAR_next_fa.notna() & pairs.WAR_next_internal.notna()
    for col, source in [("forecast_gain","ExpectedWAR_zero_if_absent"),("baseline_gain","WAR"),
                        ("realized_gain","ScenarioWAR_zero_if_absent")]:
        result[col] = pairs[source+"_fa"] - pairs[source+"_internal"]
    assert result[["forecast_gain","baseline_gain","realized_gain"]].notna().all().all()
    rows.append(result)

pairs = pd.concat(rows, ignore_index=True)
summary = []
for year, group in pairs.groupby("year"):
    for scope, sample in [("all", group), ("both_recorded", group[group.both_recorded])]:
        for method in ["forecast_gain", "baseline_gain"]:
            for test in ["all_pairs", "gain_at_least_1", "best_per_slot_at_least_1"]:
                selected = sample
                if test == "best_per_slot_at_least_1":
                    # Select recommendations before filtering on observed outcomes.
                    ranked = group.sort_values([method,"PlayerId_fa"], ascending=[False,True])
                    best = ranked.drop_duplicates(["Team_internal","Position"])
                    selected = sample.loc[sample.index.intersection(best.index)]
                if test != "all_pairs":
                    selected = selected[selected[method].ge(1)]
                actual = selected.realized_gain
                summary.append(dict(year=year, scope=scope, method=method, test=test,
                    comparisons=len(selected), finished_ahead=int(actual.gt(0).sum()),
                    hit_pct=100*actual.gt(0).mean(), gap_mae=(selected[method]-actual).abs().mean()))
for name, frame in [("upgrade_pairs",pairs),("upgrade_coverage",pd.DataFrame(coverage)),
                    ("upgrade_summary",pd.DataFrame(summary))]:
    frame.to_csv(reports / f"{name}.csv", index=False)
print(pd.DataFrame(summary).query("scope == 'all'").round(3).to_string(index=False))
print(pd.DataFrame(coverage).to_string(index=False))
