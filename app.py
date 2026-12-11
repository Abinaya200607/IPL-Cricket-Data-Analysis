
import streamlit as st
import pandas as pd
import numpy as np

# =====================================================
# IPL ANALYTICS - COMPLETE DASHBOARD
# Theme: Midnight Navy + Electric Teal
# =====================================================

st.set_page_config(
    page_title="IPL Analytics Pro",
    page_icon="🏏",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -------------------- THEME --------------------

st.markdown("""
<style>
.stApp {
    background-color: #101D32;
    color: #FFFFFF;
}
[data-testid="stSidebar"] {
    background-color: #172840;
}
h1, h2, h3, h4, p, label {
    color: #FFFFFF !important;
}
.metric-card {
    background: #1B2B43;
    padding: 20px;
    border-radius: 14px;
    border-left: 4px solid #20C9B0;
    min-height: 110px;
}
.metric-value {
    font-size: 29px;
    font-weight: 700;
    color: #FFFFFF;
}
.metric-label {
    color: #20C9B0;
    font-size: 13px;
    font-weight: 600;
}
div.stButton > button {
    background: #20C9B0 !important;
    color: #082D32 !important;
    -webkit-text-fill-color: #082D32 !important;
    border: none;
    border-radius: 9px;
    font-weight: 700;
    min-height: 42px;
    width: 100%;
}
div.stButton > button:hover {
    background: #FFFFFF !important;
    color: #101D32 !important;
    -webkit-text-fill-color: #101D32 !important;
}
[data-testid="stMetric"] {
    background: #1B2B43;
    padding: 14px;
    border-radius: 10px;
}
[data-testid="stDataFrame"] {
    border: 1px solid #20C9B0;
    border-radius: 8px;
}
hr {
    border-color: #20C9B0;
}
</style>
""", unsafe_allow_html=True)


# -------------------- LOAD DATA --------------------

@st.cache_resource
def load_data():

    # Read only the columns needed.
    match_columns = [
        "match_id", "season", "date", "team",
        "venue", "city", "toss_winner", "toss_decision",
        "player_of_match", "winner", "winner_runs",
        "winner_wickets", "outcome", "method",
        "target_runs", "target_overs", "match_type"
    ]

    delivery_columns = [
        "match_id", "season", "start_date", "venue",
        "innings", "ball", "actual_delivery",
        "batting_team", "bowling_team",
        "striker", "non_striker", "bowler",
        "runs_off_bat", "extras", "wides", "noballs",
        "byes", "legbyes", "penalty",
        "wicket_type", "player_dismissed"
    ]

    # Detect columns present in the files.
    match_header = pd.read_csv("matches.csv", nrows=0).columns
    delivery_header = pd.read_csv("deliveries.csv", nrows=0).columns

    available_match_columns = [
        c for c in match_columns if c in match_header
    ]
    available_delivery_columns = [
        c for c in delivery_columns if c in delivery_header
    ]

    matches = pd.read_csv(
        "matches.csv",
        usecols=available_match_columns,
        low_memory=False,
        dtype={"match_id": "string"}
    )

    deliveries = pd.read_csv(
        "deliveries.csv",
        usecols=available_delivery_columns,
        low_memory=False,
        dtype={"match_id": "string"}
    )

    for col in ["runs_off_bat", "extras", "wides", "noballs",
                "byes", "legbyes", "penalty"]:
        if col in deliveries.columns:
            deliveries[col] = pd.to_numeric(
                deliveries[col], errors="coerce"
            ).fillna(0)

    if "season" in matches.columns:
        matches["season"] = matches["season"].astype("string")

    if "season" in deliveries.columns:
        deliveries["season"] = deliveries["season"].astype("string")

    return matches, deliveries


try:
    matches, deliveries = load_data()
except Exception as error:
    st.error("Unable to load the IPL CSV files.")
    st.write("Check that matches.csv and deliveries.csv are in the app folder.")
    st.code(str(error))
    st.stop()


# -------------------- PREPARE DATA --------------------

matches["match_id"] = matches["match_id"].astype(str)
deliveries["match_id"] = deliveries["match_id"].astype(str)

unique_matches = matches.drop_duplicates(
    subset=["match_id"]
).copy()

deliveries["total_runs"] = (
    deliveries["runs_off_bat"] + deliveries["extras"]
)

total_matches = unique_matches["match_id"].nunique()
total_runs = int(deliveries["total_runs"].sum())

team_names = set()

for col in ["batting_team", "bowling_team"]:
    if col in deliveries.columns:
        team_names.update(
            deliveries[col].dropna().astype(str).unique()
        )

team_names = sorted(team_names)

total_teams = len(team_names)

seasons = sorted(
    matches["season"].dropna().astype(str).unique().tolist()
) if "season" in matches.columns else []

total_seasons = len(seasons)

players = sorted(
    deliveries["striker"].dropna().astype(str).unique().tolist()
) if "striker" in deliveries.columns else []


# -------------------- CRICKET CALCULATIONS --------------------

# Legal balls for bowling: wides and no-balls are excluded.
deliveries["wides"] = deliveries.get(
    "wides", pd.Series(0, index=deliveries.index)
)
deliveries["noballs"] = deliveries.get(
    "noballs", pd.Series(0, index=deliveries.index)
)

deliveries["legal_ball"] = (
    (deliveries["wides"] == 0) &
    (deliveries["noballs"] == 0)
).astype(int)

# Batting balls faced: wides are excluded.
deliveries["batting_ball"] = (
    deliveries["wides"] == 0
).astype(int)

# Wickets credited to the bowler.
non_bowler_wickets = [
    "run out",
    "retired hurt",
    "retired out",
    "obstructing the field"
]

if "wicket_type" in deliveries.columns:
    deliveries["bowler_wicket"] = (
        deliveries["wicket_type"].notna() &
        ~deliveries["wicket_type"].astype(str).str.lower().isin(
            non_bowler_wickets
        )
    ).astype(int)
else:
    deliveries["bowler_wicket"] = 0


def batting_table(data):

    if data.empty:
        return pd.DataFrame()

    result = data.groupby("striker").agg(
        Runs=("runs_off_bat", "sum"),
        Balls=("batting_ball", "sum"),
        Innings=("match_id", "count")
    ).reset_index()

    result = result.rename(columns={"striker": "Player"})

    result["Strike Rate"] = np.where(
        result["Balls"] > 0,
        result["Runs"] / result["Balls"] * 100,
        0
    )

    if "runs_off_bat" in data.columns:
        fours = data[data["runs_off_bat"] == 4].groupby(
            "striker"
        ).size()
        sixes = data[data["runs_off_bat"] == 6].groupby(
            "striker"
        ).size()

        result["Fours"] = result["Player"].map(fours).fillna(0)
        result["Sixes"] = result["Player"].map(sixes).fillna(0)

    return result.sort_values("Runs", ascending=False)


def bowling_table(data):

    if data.empty:
        return pd.DataFrame()

    result = data.groupby("bowler").agg(
        Runs=("total_runs", "sum"),
        Legal_Balls=("legal_ball", "sum"),
        Wickets=("bowler_wicket", "sum")
    ).reset_index()

    result = result.rename(columns={"bowler": "Bowler"})

    # Byes and leg-byes are not charged to the bowler.
    if "byes" in data.columns and "legbyes" in data.columns:
        charged = (
            data["runs_off_bat"] +
            data.get("wides", 0) +
            data.get("noballs", 0)
        )
        charged_by_bowler = data.assign(
            charged_runs=charged
        ).groupby("bowler")["charged_runs"].sum()

        result["Runs"] = result["Bowler"].map(
            charged_by_bowler
        ).fillna(0)

    result["Overs"] = (
        result["Legal_Balls"] // 6
    ).astype(str) + "." + (
        result["Legal_Balls"] % 6
    ).astype(str)

    result["Economy"] = np.where(
        result["Legal_Balls"] > 0,
        result["Runs"] / result["Legal_Balls"] * 6,
        0
    )

    return result.sort_values(
        ["Wickets", "Economy"],
        ascending=[False, True]
    )


# -------------------- SIDEBAR NAVIGATION --------------------

st.sidebar.title("🏏 IPL ANALYTICS")
st.sidebar.caption("Cricket Data Intelligence")

pages = [
    "Dashboard",
    "Match Centre",
    "Batting Analysis",
    "Bowling Analysis",
    "Teams Analysis",
    "Season Analysis",
    "Venue Analysis",
    "Toss Analysis",
    "Player Centre",
    "Live Cricket"
]

if "selected_page" not in st.session_state:
    st.session_state["selected_page"] = "Dashboard"

page = st.sidebar.radio(
    "NAVIGATION",
    pages,
    key="selected_page"
)
st.sidebar.divider()
st.sidebar.caption("Midnight Navy | Electric Teal")
st.sidebar.caption("Historical IPL Dataset")


# -------------------- HEADER --------------------

st.title("🏏 IPL ANALYTICS DASHBOARD")
st.caption("Complete Cricket Performance & Match Analysis")


# -------------------- DASHBOARD --------------------

if page == "Dashboard":

    st.markdown(
        "<h3 style='color:#20C9B0'>SEASON OVERVIEW</h3>",
        unsafe_allow_html=True
    )

    c1, c2, c3, c4 = st.columns(4)

    cards = [
        ("TOTAL MATCHES", total_matches, "Matches"),
        ("TOTAL RUNS", f"{total_runs:,}", "Runs"),
        ("TOTAL TEAMS", total_teams, "Teams"),
        ("IPL SEASONS", total_seasons, "Seasons")
    ]

    columns = [c1, c2, c3, c4]

    for col, card in zip(columns, cards):
        with col:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">{card[0]}</div>
                <div class="metric-value">{card[1]}</div>
            </div>
            """, unsafe_allow_html=True)

    st.divider()
    st.subheader("Explore Analytics")

    nav_columns = st.columns(3)

    button_pages = [
        ("🏏 Match Centre", "Match Centre"),
        ("🏆 Batting Records", "Batting Analysis"),
        ("🎯 Bowling Records", "Bowling Analysis"),
        ("👥 Team Statistics", "Teams Analysis"),
        ("📅 Season Reports", "Season Analysis"),
        ("🏟️ Venue Reports", "Venue Analysis"),
        ("🪙 Toss Statistics", "Toss Analysis"),
        ("⭐ Player Centre", "Player Centre"),
        ("🔴 Live Cricket", "Live Cricket")
    ]

    for i, (label, target) in enumerate(button_pages):
        with nav_columns[i % 3]:
            if st.button(label, key=f"nav_{i}"):
                st.session_state["selected_page"] = target
                st.rerun()

    st.divider()

    left, right = st.columns(2)

    with left:
        st.subheader("Top 10 Run Scorers")
        bat = batting_table(deliveries)
        st.dataframe(
            bat.head(10),
            width="stretch",
            hide_index=True
        )

    with right:
        st.subheader("Top 10 Wicket Takers")
        bowl = bowling_table(deliveries)
        st.dataframe(
            bowl.head(10),
            width="stretch",
            hide_index=True
        )

    st.subheader("Season-wise Total Runs")

    if "season" in deliveries.columns:
        season_runs = deliveries.groupby(
            "season"
        )["total_runs"].sum().sort_index()

        st.bar_chart(season_runs)


# -------------------- MATCH CENTRE --------------------

elif page == "Match Centre":

    st.header("🏏 IPL Match Centre")
    st.write("Search, filter and explore historical IPL matches.")

    filtered = unique_matches.copy()

    search = st.text_input(
        "🔍 Search match, team, venue, winner or match ID"
    )

    season_options = sorted(
        filtered["season"].dropna().astype(str).unique(),
        reverse=True
    ) if "season" in filtered.columns else []

    selected_season = st.selectbox(
        "Filter by Season",
        ["All Seasons"] + season_options
    )

    if selected_season != "All Seasons":
        filtered = filtered[
            filtered["season"].astype(str) == selected_season
        ]

    if search.strip():
        search_columns = [
            c for c in [
                "match_id", "season", "date", "team",
                "venue", "toss_winner", "winner",
                "player_of_match"
            ] if c in filtered.columns
        ]

        search_mask = filtered[search_columns].astype(str).apply(
            lambda col: col.str.contains(
                search.strip(), case=False, na=False
            )
        ).any(axis=1)

        filtered = filtered[search_mask]

    st.metric("Matches Found", len(filtered))

    display_columns = [
        c for c in [
            "match_id", "season", "date", "team",
            "venue", "winner", "player_of_match"
        ] if c in filtered.columns
    ]

    st.dataframe(
        filtered[display_columns],
        width="stretch",
        hide_index=True
    )

    if not filtered.empty:

        match_ids = filtered["match_id"].astype(str).tolist()

        selected_id = st.selectbox(
            "Select Match ID for Full Details",
            match_ids
        )

        selected = filtered[
            filtered["match_id"].astype(str) == selected_id
        ].iloc[0]

        st.divider()
        st.subheader("Selected Match Information")

        detail_columns = [
            c for c in [
                "match_id", "season", "date", "team",
                "venue", "city", "toss_winner",
                "toss_decision", "winner",
                "winner_runs", "winner_wickets",
                "player_of_match", "outcome", "method"
            ] if c in selected.index
        ]

        for col in detail_columns:
            st.write(
                f"**{col.replace('_', ' ').title()}:** "
                f"{selected[col]}"
            )

        match_balls = deliveries[
            deliveries["match_id"] == selected_id
        ].copy()

        if not match_balls.empty:

            st.divider()
            st.subheader("Match Scorecard")

            if "innings" in match_balls.columns:
                for innings_number in sorted(
                    match_balls["innings"].dropna().unique()
                ):

                    innings_data = match_balls[
                        match_balls["innings"] == innings_number
                    ]

                    batting_team = (
                        innings_data["batting_team"].iloc[0]
                        if "batting_team" in innings_data.columns
                        else "Batting Team"
                    )

                    score = int(innings_data["total_runs"].sum())

                    wickets = int(
                        innings_data["bowler_wicket"].sum()
                    )

                    legal_balls = int(
                        innings_data["legal_ball"].sum()
                    )

                    st.markdown(
                        f"### {batting_team} — {score}/{wickets}"
                    )

                    st.write(
                        f"Overs: {legal_balls // 6}."
                        f"{legal_balls % 6}"
                    )

                    if "striker" in innings_data.columns:
                        st.write("**Batting Scorecard**")
                        st.dataframe(
                            batting_table(innings_data),
                            width="stretch",
                            hide_index=True
                        )

                    if "bowler" in innings_data.columns:
                        st.write("**Bowling Scorecard**")
                        st.dataframe(
                            bowling_table(innings_data),
                            width="stretch",
                            hide_index=True
                        )

                    with st.expander(
                        f"View Innings {innings_number} Ball-by-Ball"
                    ):
                        ball_columns = [
                            c for c in [
                                "ball", "actual_delivery",
                                "striker", "bowler",
                                "runs_off_bat", "extras",
                                "wicket_type", "player_dismissed"
                            ] if c in innings_data.columns
                        ]

                        st.dataframe(
                            innings_data[ball_columns],
                            width="stretch",
                            hide_index=True
                        )

        else:
            st.info("Ball-by-ball data is not available.")

    else:
        st.warning("No matches found. Try another search.")


# -------------------- BATTING ANALYSIS --------------------

elif page == "Batting Analysis":

    st.header("🏆 Batting Performance Centre")

    bat_data = deliveries.copy()

    if "season" in bat_data.columns:
        selected = st.selectbox(
            "Select Season",
            ["All Seasons"] + seasons,
            key="bat_season"
        )

        if selected != "All Seasons":
            bat_data = bat_data[
                bat_data["season"].astype(str) == selected
            ]

    bat = batting_table(bat_data)

    if not bat.empty:

        st.subheader("Orange Cap Leaderboard")

        top = bat.iloc[0]

        c1, c2, c3 = st.columns(3)
        c1.metric("Top Run Scorer", top["Player"])
        c2.metric("Total Runs", int(top["Runs"]))
        c3.metric("Strike Rate", round(top["Strike Rate"], 2))

        st.subheader("Top 10 Run Scorers")
        st.dataframe(
            bat.head(10),
            width="stretch",
            hide_index=True
        )

        st.subheader("Runs Comparison")
        st.bar_chart(
            bat.head(10).set_index("Player")["Runs"]
        )

        st.subheader("Player Search")
        player_search = st.text_input(
            "Search Batter Name",
            key="batter_search"
        )

        if player_search:
            result = bat[
                bat["Player"].str.contains(
                    player_search, case=False, na=False
                )
            ]
            st.dataframe(
                result,
                width="stretch",
                hide_index=True
            )

    else:
        st.info("No batting data available.")


# -------------------- BOWLING ANALYSIS --------------------

elif page == "Bowling Analysis":

    st.header("🎯 Bowling Performance Centre")

    bowl_data = deliveries.copy()

    if "season" in bowl_data.columns:
        selected = st.selectbox(
            "Select Season",
            ["All Seasons"] + seasons,
            key="bowl_season"
        )

        if selected != "All Seasons":
            bowl_data = bowl_data[
                bowl_data["season"].astype(str) == selected
            ]

    bowl = bowling_table(bowl_data)

    if not bowl.empty:

        st.subheader("Purple Cap Leaderboard")

        top = bowl.iloc[0]

        c1, c2, c3 = st.columns(3)
        c1.metric("Top Wicket Taker", top["Bowler"])
        c2.metric("Wickets", int(top["Wickets"]))
        c3.metric("Economy", round(top["Economy"], 2))

        st.subheader("Top 10 Wicket Takers")
        st.dataframe(
            bowl.head(10),
            width="stretch",
            hide_index=True
        )

        st.subheader("Wicket Comparison")
        st.bar_chart(
            bowl.head(10).set_index("Bowler")["Wickets"]
        )

        st.subheader("Bowler Search")
        bowler_search = st.text_input(
            "Search Bowler Name",
            key="bowler_search"
        )

        if bowler_search:
            result = bowl[
                bowl["Bowler"].str.contains(
                    bowler_search, case=False, na=False
                )
            ]
            st.dataframe(
                result,
                width="stretch",
                hide_index=True
            )

    else:
        st.info("No bowling data available.")


# -------------------- TEAM ANALYSIS --------------------

elif page == "Teams Analysis":

    st.header("👥 IPL Team Analysis")

    team_runs = deliveries.groupby(
        "batting_team"
    )["total_runs"].sum().sort_values(ascending=False)

    st.subheader("Team-wise Total Runs")
    st.bar_chart(team_runs)

    st.dataframe(
        team_runs.reset_index().rename(
            columns={
                "batting_team": "Team",
                "total_runs": "Total Runs"
            }
        ),
        width="stretch",
        hide_index=True
    )

    if "winner" in unique_matches.columns:

        wins = unique_matches["winner"].value_counts()

        st.subheader("Team-wise Match Wins")
        st.bar_chart(wins)

        st.dataframe(
            wins.reset_index().rename(
                columns={
                    "winner": "Team",
                    "count": "Wins"
                }
            ),
            width="stretch",
            hide_index=True
        )

    selected_team = st.selectbox(
        "Explore Individual Team",
        team_names
    )

    team_data = deliveries[
        (deliveries["batting_team"] == selected_team) |
        (deliveries["bowling_team"] == selected_team)
    ]

    st.write(f"**{selected_team}**")
    st.metric(
        "Matches Played",
        team_data["match_id"].nunique()
    )


# -------------------- SEASON ANALYSIS --------------------

elif page == "Season Analysis":

    st.header("📅 IPL Season Analysis")

    if "season" in unique_matches.columns:

        season_matches = unique_matches.groupby(
            "season"
        )["match_id"].nunique()

        st.subheader("Matches Per Season")
        st.bar_chart(season_matches)

        season_runs = deliveries.groupby(
            "season"
        )["total_runs"].sum()

        st.subheader("Runs Per Season")
        st.bar_chart(season_runs)

        season_summary = pd.DataFrame({
            "Matches": season_matches,
            "Runs": season_runs
        }).fillna(0)

        st.subheader("Season Statistics")
        st.dataframe(
            season_summary.reset_index(),
            width="stretch",
            hide_index=True
        )

        selected_season = st.selectbox(
            "Explore a Season",
            seasons,
            key="season_explore"
        )

        selected_matches = unique_matches[
            unique_matches["season"].astype(str) == selected_season
        ]

        st.write(f"Matches in {selected_season}")
        st.dataframe(
            selected_matches,
            width="stretch",
            hide_index=True
        )


# -------------------- VENUE ANALYSIS --------------------

elif page == "Venue Analysis":

    st.header("🏟️ Stadium & Venue Analysis")

    if "venue" in unique_matches.columns:

        venue_matches = unique_matches[
            "venue"
        ].value_counts()

        st.subheader("Matches by Venue")
        st.bar_chart(venue_matches.head(15))

        st.dataframe(
            venue_matches.reset_index().rename(
                columns={
                    "venue": "Venue",
                    "count": "Matches"
                }
            ),
            width="stretch",
            hide_index=True
        )

        selected_venue = st.selectbox(
            "Select Stadium",
            sorted(
                unique_matches["venue"].dropna().unique()
            )
        )

        venue_data = unique_matches[
            unique_matches["venue"] == selected_venue
        ]

        st.subheader("Venue Match Records")
        st.dataframe(
            venue_data,
            width="stretch",
            hide_index=True
        )

        if "winner" in venue_data.columns:
            st.subheader("Most Successful Teams at Venue")
            st.bar_chart(venue_data["winner"].value_counts())


# -------------------- TOSS ANALYSIS --------------------

elif page == "Toss Analysis":

    st.header("🪙 Toss & Match Result Analysis")

    if "toss_decision" in unique_matches.columns:

        st.subheader("Toss Decision Count")

        toss_counts = unique_matches[
            "toss_decision"
        ].value_counts()

        st.bar_chart(toss_counts)

        st.dataframe(
            toss_counts.reset_index().rename(
                columns={
                    "toss_decision": "Decision",
                    "count": "Matches"
                }
            ),
            width="stretch",
            hide_index=True
        )

    if "toss_winner" in unique_matches.columns and "winner" in unique_matches.columns:

        toss_data = unique_matches.dropna(
            subset=["toss_winner", "winner"]
        ).copy()

        toss_data["Toss Winner Also Won Match"] = (
            toss_data["toss_winner"] == toss_data["winner"]
        )

        toss_success = toss_data[
            "Toss Winner Also Won Match"
        ].value_counts()

        st.subheader("Did Toss Winners Win the Match?")
        st.bar_chart(toss_success)

        st.metric(
            "Toss Winner Also Won",
            int(toss_data["Toss Winner Also Won Match"].sum())
        )

        toss_decision_analysis = toss_data.groupby(
            ["toss_decision", "Toss Winner Also Won Match"]
        ).size().unstack(fill_value=0)

        st.subheader("Toss Decision vs Match Result")
        st.dataframe(
            toss_decision_analysis,
            width="stretch"
        )


# -------------------- PLAYER CENTRE --------------------

elif page == "Player Centre":

    st.header("⭐ IPL Player Centre")

    player_name = st.selectbox(
        "Select Player",
        players
    )

    player_batting = deliveries[
        deliveries["striker"] == player_name
    ]

    player_bowling = deliveries[
        deliveries["bowler"] == player_name
    ]

    st.subheader("Batting Performance")

    runs = int(player_batting["runs_off_bat"].sum())
    balls = int(player_batting["batting_ball"].sum())

    strike_rate = (
        runs / balls * 100 if balls > 0 else 0
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Runs", runs)
    c2.metric("Balls Faced", balls)
    c3.metric("Strike Rate", round(strike_rate, 2))

    st.subheader("Bowling Performance")

    if not player_bowling.empty:

        wickets = int(
            player_bowling["bowler_wicket"].sum()
        )

        legal_balls = int(
            player_bowling["legal_ball"].sum()
        )

        conceded = (
            player_bowling["runs_off_bat"] +
            player_bowling["wides"] +
            player_bowling["noballs"]
        ).sum()

        economy = (
            conceded / legal_balls * 6
            if legal_balls > 0 else 0
        )

        b1, b2, b3 = st.columns(3)
        b1.metric("Wickets", wickets)
        b2.metric("Legal Balls", legal_balls)
        b3.metric("Economy", round(economy, 2))

    else:
        st.markdown("""
<div style="
    background-color: #1B2B43;
    color: #FFFFFF;
    padding: 16px;
    border-left: 4px solid #20C9B0;
    border-radius: 10px;
    font-size: 15px;
">
    🏏 No bowling records available for this player.
    <br>
    <span style="color: #20C9B0;">
        This player has no recorded bowling statistics in the selected IPL data.
    </span>
</div>
""", unsafe_allow_html=True)

    st.subheader("Player Match History")

    player_matches = deliveries[
        (deliveries["striker"] == player_name) |
        (deliveries["bowler"] == player_name)
    ]["match_id"].unique()

    history = unique_matches[
        unique_matches["match_id"].isin(player_matches)
    ]

    st.dataframe(
        history,
        width="stretch",
        hide_index=True
    )


# -------------------- LIVE CRICKET --------------------

elif page == "Live Cricket":

    import json
    from urllib.request import urlopen
    from urllib.parse import urlencode

    st.header("🔴 Live Cricket Centre")
    st.caption("CricketData API | Match Centre")

    @st.cache_data(ttl=900)
    def get_current_matches(api_key):
        params = urlencode({
            "apikey": api_key,
            "offset": 0
        })

        url = "https://api.cricapi.com/v1/currentMatches?" + params

        try:
            with urlopen(url, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))

            if result.get("status") != "success":
                return None, "API request failed."

            return result.get("data", []), None

        except Exception:
            return None, "Unable to connect. Check your internet and API key."

    def get_match_category(match):
        status = str(match.get("status", "")).lower()

        if match.get("matchEnded") is True:
            return "COMPLETED"

        if any(word in status for word in [
            "won by", "draw", "no result", "abandoned", "match tied"
        ]):
            return "COMPLETED"

        if match.get("matchStarted") is True:
            return "LIVE"

        if any(word in status for word in [
            "live", "in progress", "innings break", "stumps"
        ]):
            return "LIVE"

        return "UPCOMING"

    api_key = st.secrets.get("CRICKET_API_KEY", "")

    if not api_key:
        st.error("API key not found in secrets.toml.")

    else:

        top1, top2 = st.columns([3, 1])

        with top1:
            st.subheader("Match Dashboard")

        with top2:
            if st.button("🔄 Refresh Matches", use_container_width=True):
                get_current_matches.clear()
                st.rerun()

        matches, error = get_current_matches(api_key)

        if error:
            st.error(error)

        else:

            live_matches = [
                m for m in matches
                if get_match_category(m) == "LIVE"
            ]

            completed_matches = [
                m for m in matches
                if get_match_category(m) == "COMPLETED"
            ]

            upcoming_matches = [
                m for m in matches
                if get_match_category(m) == "UPCOMING"
            ]

            st.markdown("""
            <style>
            div.stButton > button {
                background: #20C9B0 !important;
                color: #082D32 !important;
                font-weight: 700 !important;
                border-radius: 9px !important;
                min-height: 43px;
            }
            </style>
            """, unsafe_allow_html=True)

            c1, c2, c3 = st.columns(3)

            c1.metric("🔴 LIVE", len(live_matches))
            c2.metric("🏆 COMPLETED", len(completed_matches))
            c3.metric("⏳ UPCOMING", len(upcoming_matches))

            st.divider()

            category = st.radio(
                "SELECT MATCH CATEGORY",
                ["LIVE", "COMPLETED", "UPCOMING"],
                horizontal=True,
                key="live_match_category"
            )

            if category == "LIVE":
                selected_matches = live_matches

            elif category == "COMPLETED":
                selected_matches = completed_matches

            else:
                selected_matches = upcoming_matches

            st.subheader(f"{category} MATCHES")

            if not selected_matches:
             st.markdown(
    f"""
    <div style="
        background-color:#1B2B43;
        color:#FFFFFF;
        padding:20px;
        border-left:4px solid #20C9B0;
        border-radius:10px;
        text-align:center;
        font-size:17px;
        font-weight:600;">
        No {category.lower()} matches available right now.
    </div>
    """,
    unsafe_allow_html=True
)   

            else:

                for index, match in enumerate(selected_matches):

                    with st.container(border=True):

                        match_name = match.get("name", "Cricket Match")

                        st.markdown(f"### 🏏 {match_name}")

                        teams = match.get("teams") or []

                        if teams:
                            st.write("**Teams:**", " vs ".join(teams))

                        scores = match.get("score") or []

                        if scores:
                            st.markdown("#### 🏏 Score")

                            score_cols = st.columns(len(scores))

                            for i, inning in enumerate(scores):
                                with score_cols[i]:
                                    st.metric(
                                        inning.get("inning", f"Innings {i+1}"),
                                        f"{inning.get('r', 0)}/{inning.get('w', 0)}",
                                        f"{inning.get('o', 0)} overs"
                                    )

                        else:
                            st.info("Score not available yet.")

                        st.write(
                            "**Status:**",
                            match.get("status", "Not available")
                        )

                        with st.expander("View Match Details"):

                            st.write(
                                "**Match Type:**",
                                match.get("matchType", "N/A")
                            )

                            st.write(
                                "**Venue:**",
                                match.get("venue", "N/A")
                            )

                            st.write(
                                "**Date:**",
                                match.get("date", "N/A")
                            )

                            st.write(
                                "**Match ID:**",
                                match.get("id", "N/A")
                            )

            st.caption(
                "Match information is cached for 15 minutes. "
                "Use Refresh Matches to fetch updated data."
            )





# -------------------- FOOTER --------------------

st.divider()

st.markdown(
    "<p style='text-align:center;color:#20C9B0'>"
    "IPL ANALYTICS PRO | Cricket Data Analysis & Performance Insights"
    "</p>",
    unsafe_allow_html=True
)
