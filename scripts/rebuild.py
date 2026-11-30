"""Execute each saved notebook's Python cells in order from the repository."""
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
os.chdir(root)
Path("reports").mkdir(exist_ok=True)
def run(script, *args):
    subprocess.run([sys.executable, str(root / "scripts" / script), *args], check=True)

for path in sorted(Path("notebooks").glob("*.ipynb")):
    print(path.name, flush=True)
    namespace = {"__name__":"__main__"}
    for index, cell in enumerate(json.loads(path.read_text(encoding="utf-8"))["cells"]):
        if cell["cell_type"] == "code":
            exec(compile("".join(cell["source"]), f"{path}:cell {index+1}", "exec"), namespace)
    if path.name.startswith("01_"):
        run("merge_fielding.py","--batting","data/raw/fangraphs-leaderboards(3).csv",
            "--fielding","data/raw/Fielding-Leaderboards.csv","--primary-dh",
            "data/raw/fangraphs_primary_dh_2015_2026(1).csv","--non-pitchers",
            "data/raw/fangraphs_non_pitchers_2015_2026.csv")
run("backtest_roster_upgrades.py")
run("build_planner.py")
