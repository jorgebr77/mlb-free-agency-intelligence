"""Populate the public demo with locally computed project forecasts."""
from pathlib import Path
import json
import re
import pandas as pd

root = Path(__file__).resolve().parents[1]
reports = root / "reports"
data = pd.read_csv(root / "data/processed/non_pitcher_war_candidates.csv")
forecast = pd.read_csv(reports / "all_hitter_multiyear_2027.csv")
players = forecast.merge(data.loc[data.Season.eq(2026)], on=["Name","PlayerId"], validate="one_to_one")
assert len(players) == len(forecast)
hitters, paths = [], {}
for row in players.sort_values(["Name","PlayerId"]).itertuples():
    pid = str(row.PlayerId)
    positions = set(str(row.DefensivePositions).split("/")) & set("C 1B 2B 3B SS LF CF RF".split())
    if positions.intersection({"LF","CF","RF"}):
        positions.update(["LF","CF","RF"])
    if row.FanGraphsPrimaryDH:
        positions.add("DH")
    hitters.append([pid,row.Name,row.WAR2027,sorted(positions)])
    paths[pid] = [row.WAR2027,row.WAR2028,row.WAR2029,row.WAR2030]
board = pd.read_csv(reports / "free_agent_modeled_prices_2027.csv")
shortlist = pd.read_csv(reports / "shortlist_candidates_2027.csv").merge(
    board[["Player","PlayerId"]], on="Player", validate="one_to_one")
offers, contracts = [], []
for row in shortlist.itertuples():
    pid = str(int(row.PlayerId))
    assert pid in paths
    offers.append([row.Player,row.Position,row.WAR2027,row.DownsideWAR,row.AAV_M,row.DownsideAAV_M,row.PriceSource])
    contracts.append([row.Player,row.Position,pid,int(row.Years),row.Total_M])
page = (root / "index.html").read_text(encoding="utf-8")
for name, records in dict(H=hitters,F=offers,trajectories=paths,contractOffers=contracts).items():
    payload = json.dumps(records, allow_nan=False).replace("<", r"\u003c")
    page, count = re.subn(rf"^const {name}\s*=.*?;$", lambda _:f"const {name}={payload};",page,flags=re.M)
    assert count == 1
page = (page.replace("FICTIONAL DEMO","NOV 17, 2026 SNAPSHOT").replace("fictional demo","November 17, 2026 market snapshot")
        .replace("Four fictional hitters · Two illustrative offers",f"{len(hitters)} hitter forecasts · {len(contracts)} priced free agents")
        .replace("This demo has sample players at SS and in the outfield.","Starter lists use 2026 fielding positions.")
        .replace("mlb-demo-v","mlb-planner-v"))
(reports / "mlb-roster-planner.html").write_text(page,encoding="utf-8")
