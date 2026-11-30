"""Attach season-level defensive positions to a FanGraphs batting export."""

import argparse
import math
from pathlib import Path

import pandas as pd


KEY = ["PlayerId", "Season"]
DEFENSIVE_POSITIONS = {"C", "1B", "2B", "3B", "SS", "LF", "CF", "RF"}
PLATE_DISCIPLINE = [
    "O-Swing%", "Z-Swing%", "O-Contact%", "Z-Contact%",
    "Swing%", "Contact%", "Zone%", "SwStr%",
]


def merge_fielding(batting_path, fielding_path, output_dir, primary_dh_path=None,
                   non_pitchers_path=None):
    batting = pd.read_csv(batting_path, encoding="utf-8-sig")
    fielding = pd.read_csv(fielding_path, encoding="utf-8-sig", dtype={"Inn": "string"})
    batting_columns = KEY + ["MLBAMID", "Name", "PA", "WAR", *PLATE_DISCIPLINE]
    fielding_columns = KEY + ["MLBAMID", "Pos", "Inn"]
    for source, required in [(batting, batting_columns), (fielding, fielding_columns)]:
        missing = set(required) - set(source)
        if missing:
            raise ValueError(f"Missing columns: {sorted(missing)}")
        if source[KEY + ["MLBAMID"]].isna().any().any():
            raise ValueError("Player IDs and seasons are required.")
    if batting.duplicated(KEY).any():
        raise ValueError("Batting must contain one row per player and season.")
    if fielding.duplicated(KEY + ["Pos"]).any():
        raise ValueError("Fielding must contain season totals for each position. Export with Split Teams off.")
    if not fielding.Pos.isin(DEFENSIVE_POSITIONS | {"P"}).all():
        raise ValueError("Unexpected position in fielding export.")
    if set(batting.Season) != set(fielding.Season):
        raise ValueError("Batting and fielding exports must cover the same seasons.")

    ids = fielding[KEY + ["MLBAMID"]].merge(
        batting[KEY + ["MLBAMID"]], on=KEY, validate="many_to_one",
        suffixes=("_fielding", "_batting"),
    )
    if ids.MLBAMID_fielding.ne(ids.MLBAMID_batting).any():
        raise ValueError("PlayerId matches with conflicting MLBAMID values.")

    # Baseball innings use .1 and .2 for one and two outs, respectively.
    parts = fielding.Inn.str.extract(r"^([0-9]+)(?:\.([012]))?$")
    if parts[0].isna().any():
        raise ValueError("Unexpected innings notation in fielding export.")
    fielding["outs"] = 3 * parts[0].astype(int) + parts[1].fillna("0").astype(int)
    active = fielding[fielding.outs.gt(0)]
    pitching = (
        active.loc[active.Pos.eq("P"), KEY]
        .assign(Pitched=True)
    )
    defense = active[active.Pos.isin(DEFENSIVE_POSITIONS)].sort_values(
        [*KEY, "outs", "Pos"], ascending=[True, True, False, True],
    )
    position_totals = defense.groupby(KEY, as_index=False).agg(
        DefensivePositions=("Pos", "/".join),
        DefensiveOuts=("outs", "sum"),
    )
    primary = defense.drop_duplicates(KEY)[KEY + ["Pos", "outs"]].rename(
        columns={"Pos": "PrimaryDefensivePosition", "outs": "PrimaryPositionOuts"}
    )
    joined = batting.merge(pitching, on=KEY, how="left", validate="one_to_one")
    joined = joined.merge(position_totals, on=KEY, how="left", validate="one_to_one")
    joined = joined.merge(primary, on=KEY, how="left", validate="one_to_one")
    joined["Pitched"] = joined.Pitched.eq(True)
    has_defense = joined.PrimaryDefensivePosition.notna()
    joined["FieldingEvidence"] = "no_fielding_record"
    joined.loc[joined.Pitched, "FieldingEvidence"] = "pitching_record_only"
    joined.loc[has_defense, "FieldingEvidence"] = "defensive_position_recorded"
    joined.loc[has_defense & joined.Pitched, "FieldingEvidence"] = "defense_and_pitching_recorded"
    for col in ["DefensiveOuts", "PrimaryPositionOuts"]:
        joined[col] = joined[col].astype("Int64")

    joined["FanGraphsPrimaryDH"] = False
    if primary_dh_path is not None:
        dh = pd.read_csv(primary_dh_path, encoding="utf-8-sig")
        dh_columns = KEY + ["MLBAMID", "PA"]
        if not set(dh_columns).issubset(dh.columns) or dh[dh_columns].isna().any().any():
            raise ValueError("Primary DH export must include player IDs, seasons and PA.")
        checked = dh[dh_columns].merge(
            batting[dh_columns], on=KEY, how="left", validate="one_to_one",
            suffixes=("_dh", "_all"),
        )
        if checked.MLBAMID_dh.ne(checked.MLBAMID_all).any() or checked.PA_dh.ne(checked.PA_all).any():
            raise ValueError("Primary DH records must match batting player IDs and full-season PA.")
        joined["FanGraphsPrimaryDH"] = pd.MultiIndex.from_frame(joined[KEY]).isin(
            pd.MultiIndex.from_frame(dh[KEY])
        )

    joined["RoleReviewNeeded"] = ~(has_defense | joined.FanGraphsPrimaryDH)
    cohort = None
    if non_pitchers_path is not None:
        non_pitchers = pd.read_csv(non_pitchers_path, encoding="utf-8-sig")
        cols = KEY + ["MLBAMID", "PA", "WAR"]
        if not set(cols).issubset(non_pitchers.columns) or non_pitchers[cols].isna().any().any():
            raise ValueError("Non-Pitchers export must include player IDs, seasons, PA, and WAR.")
        if set(non_pitchers.Season) != set(batting.Season):
            raise ValueError("Non-Pitchers export must cover the same seasons as batting.")
        checked = non_pitchers[cols].merge(
            batting[cols], on=KEY, how="left", validate="one_to_one",
            suffixes=("_np", "_all"),
        )
        war_matches = all(
            math.isclose(np_war, all_war, rel_tol=0, abs_tol=1e-10)
            for np_war, all_war in zip(checked.WAR_np, checked.WAR_all)
        )
        if (checked.MLBAMID_np.ne(checked.MLBAMID_all).any()
                or checked.PA_np.ne(checked.PA_all).any() or not war_matches):
            raise ValueError("Non-Pitchers records must match batting IDs, PA and WAR.")
        joined["FanGraphsNonPitcher"] = pd.MultiIndex.from_frame(joined[KEY]).isin(
            pd.MultiIndex.from_frame(non_pitchers[KEY])
        )
        joined["ExcludedWithPositionEvidence"] = (
            ~joined.FanGraphsNonPitcher & ~joined.RoleReviewNeeded
        )
        labels = batting[KEY + ["WAR", "PA"]].rename(columns={
            "Season": "TargetSeason", "WAR": "WAR_next", "PA": "PA_next",
        })
        cohort = joined.loc[joined.FanGraphsNonPitcher].copy()
        cohort["TargetSeason"] = cohort.Season + 1
        cohort = cohort.merge(labels, on=["PlayerId", "TargetSeason"],
                              how="left", validate="one_to_one")
        cohort["target_status"] = "next_season_record_absent"
        cohort.loc[cohort.WAR_next.notna(), "target_status"] = "observed"
        cohort.loc[cohort.TargetSeason.gt(batting.Season.max()), "target_status"] = "future_unobserved"
    review = joined.loc[joined.RoleReviewNeeded, [
        *KEY, "MLBAMID", "Name", "PA", "WAR", "FieldingEvidence"
    ]].sort_values(["PA", "Season", "PlayerId"], ascending=[False, True, True])
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    joined.sort_values(KEY).to_csv(output_dir / "batting_with_fielding.csv", index=False)
    review.to_csv(output_dir / "player_seasons_needing_role_review.csv", index=False)
    if cohort is not None:
        cohort.sort_values(KEY).to_csv(output_dir / "non_pitcher_war_candidates.csv", index=False)
    return joined


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batting", type=Path, required=True)
    parser.add_argument("--fielding", type=Path, required=True)
    parser.add_argument("--primary-dh", type=Path)
    parser.add_argument("--non-pitchers", type=Path)
    parser.add_argument("--output", type=Path, default=Path("data/processed"))
    args = parser.parse_args()
    result = merge_fielding(args.batting, args.fielding, args.output,
                            args.primary_dh, args.non_pitchers)
    print(f"Batting player-seasons: {len(result):,}")
    print(result.FieldingEvidence.value_counts().to_string())
    print(f"FanGraphs primary DH records: {result.FanGraphsPrimaryDH.sum():,}")
    print(f"Player-seasons still needing role review: {result.RoleReviewNeeded.sum():,}")
    if "FanGraphsNonPitcher" in result:
        print(f"Non-Pitchers cohort: {result.FanGraphsNonPitcher.sum():,}")
