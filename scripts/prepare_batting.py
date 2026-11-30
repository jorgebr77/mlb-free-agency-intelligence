"""Prepare a FanGraphs player-season export without imputing missing data."""
from pathlib import Path
import argparse
import hashlib
import json
import pandas as pd


def prepare(input_path, project_dir):
    input_path, project_dir = Path(input_path), Path(project_dir)
    data = pd.read_csv(input_path, encoding="utf-8-sig")
    required = ["PlayerId", "MLBAMID", "Season", "Name", "Age", "PA", "WAR"]
    absent = sorted(set(required) - set(data.columns))
    if absent:
        raise ValueError(f"Missing required columns: {absent}")
    if data[required].isna().any().any():
        raise ValueError("Missing values in required columns; inspect the source.")
    for col in ["PlayerId", "MLBAMID", "Season", "Age", "PA"]:
        values = pd.to_numeric(data[col], errors="raise")
        if not values.mod(1).eq(0).all():
            raise ValueError(f"Expected whole numbers in {col}")
        data[col] = values.astype("int64")
    data["WAR"] = pd.to_numeric(data["WAR"], errors="raise")
    if (data[["PlayerId", "MLBAMID", "PA"]] <= 0).any().any():
        raise ValueError("IDs and PA must be positive for this export.")
    if data.duplicated(["PlayerId", "Season"]).any():
        raise ValueError("Duplicate PlayerId + Season records; resolve before joining.")
    numeric = data.select_dtypes("number")
    if numeric.isin([float("inf"), float("-inf")]).any().any():
        raise ValueError("Infinite numeric values in source.")

    # FanGraphs includes default identity columns alongside custom selections.
    removed = []
    for col in ["Name", "Team", "Season"]:
        repeated = f"{col}.1"
        if repeated in data:
            if not data[col].equals(data[repeated]):
                raise ValueError(f"Conflicting repeated column: {repeated}")
            data = data.drop(columns=repeated)
            removed.append(repeated)
    data = data.sort_values(["PlayerId", "Season"]).reset_index(drop=True)

    # Exact calendar-year join, never shift() across gaps in a player's career.
    lookup = data[["PlayerId", "Season", "WAR", "PA"]].rename(
        columns={"Season": "TargetSeason", "WAR": "WAR_next", "PA": "PA_next"}
    )
    candidates = data.assign(TargetSeason=data["Season"] + 1).merge(
        lookup, on=["PlayerId", "TargetSeason"], how="left", validate="one_to_one",
        indicator=True,
    )
    last_season = int(data.Season.max())
    candidates["target_status"] = "next_season_record_absent"
    candidates.loc[candidates._merge.eq("both"), "target_status"] = "observed"
    candidates.loc[candidates.TargetSeason.gt(last_season), "target_status"] = "future_unobserved"
    candidates = candidates.drop(columns="_merge")
    candidates["position_review_status"] = "pending"
    # PA_next, WAR_next, TargetSeason and status fields are NOT model inputs.
    forecast = candidates[candidates.Season.eq(last_season)].copy()

    processed = project_dir / "data" / "processed"
    reports = project_dir / "reports"
    processed.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    data.to_csv(processed / "batting_player_seasons.csv", index=False)
    candidates.to_csv(processed / "next_season_candidates.csv", index=False)
    forecast.to_csv(processed / f"forecast_candidates_{last_season + 1}.csv", index=False)
    missing = data.isna().sum().rename("missing_rows").to_frame()
    missing["missing_percent"] = 100 * missing.missing_rows / len(data)
    missing.rename_axis("column").to_csv(reports / "missing_values.csv")
    audit = {
        "source_filename": input_path.name,
        "source_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
        "raw_rows": len(data), "raw_columns": len(data.columns) + len(removed),
        "clean_columns": len(data.columns), "removed_identical_columns": removed,
        "unique_players": int(data.PlayerId.nunique()),
        "rows_by_season": {int(k): int(v) for k, v in data.groupby("Season").size().items()},
        "target_status_counts": {str(k): int(v) for k, v in candidates.target_status.value_counts().items()},
        "forecast_candidates": len(forecast),
        "model_ready": False,
        "remaining_work": [
            "Identify position-player seasons, accounting for two-way players.",
            "Investigate missing fielding and contact data; no imputation performed.",
            "Resolve absent next-year records before defining the training population.",
            "Verify the latest season is complete and source extraction settings are documented.",
            "Use chronological validation and training-only preprocessing."
        ],
    }
    (reports / "data_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return data, candidates, forecast, audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--project-dir", type=Path, default=Path.cwd())
    args = parser.parse_args()
    _, _, _, audit = prepare(args.input, args.project_dir)
    print(json.dumps(audit, indent=2))
