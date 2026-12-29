"""
AML Polyglot BI Intelligence Platform — Streamlit 1.57 Presentation & Analytics App
Combines MongoDB 7 (BI aggregations, Time-Series, $jsonSchema) and Neo4j 5 + GDS
(PageRank, WCC, Louvain, multi-hop rings) via FastAPI.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from pyvis.network import Network

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="AML Polyglot BI",
    page_icon=":material/shield:",
    layout="wide",
)

# Shared Plotly dark slate template matching .streamlit/config.toml
PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, sans-serif", color="#E2E8F0", size=12),
    margin=dict(l=10, r=10, t=34, b=16),
    xaxis=dict(gridcolor="#1E293B", zerolinecolor="#334155", automargin=True),
    yaxis=dict(gridcolor="#1E293B", zerolinecolor="#334155", automargin=True),
    legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0),
)


@st.cache_data(ttl=300, show_spinner=False)
def fetch_json(endpoint: str):
    resp = requests.get(f"{API_URL}{endpoint}", timeout=60)
    resp.raise_for_status()
    return resp.json()


def style_fig(fig: go.Figure, height: int = 330, show_colorbar: bool = False) -> go.Figure:
    fig.update_layout(**PLOTLY_LAYOUT, height=height, coloraxis_showscale=show_colorbar)
    return fig


def render_pyvis(nodes: list[dict], edges: list[dict], height: int = 440) -> None:
    if not nodes:
        st.info("No graph nodes found for this selection.", icon=":material/info:")
        return
    net = Network(
        height=f"{height}px",
        width="100%",
        directed=True,
        bgcolor="#0F172A",
        font_color="#E2E8F0",
        cdn_resources="remote",
    )
    net.barnes_hut(gravity=-7500, spring_length=145, damping=0.25)
    for n in nodes:
        if n.get("is_focus"):
            color = {"background": "#FBBF24", "border": "#FDE68A"}
            size = 26
        elif n.get("suspicious"):
            color = {"background": "#F87171", "border": "#FCA5A5"}
            size = 20
        else:
            color = {"background": "#60A5FA", "border": "#93C5FD"}
            size = 15
        net.add_node(
            n["id"],
            label=n["label"],
            title=f"Account: {n['id']} | Suspicious: {n.get('suspicious', False)}",
            color=color,
            size=size,
            borderWidth=2,
        )
    for e in edges:
        edge_color = "#F87171" if e.get("is_laundering") else "#475569"
        net.add_edge(
            e["source"],
            e["target"],
            title=e.get("label", ""),
            label=e.get("label", ""),
            color=edge_color,
            width=2.2 if e.get("is_laundering") else 1.2,
            arrows="to",
        )
    with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as tmp:
        net.save_graph(tmp.name)
        html = Path(tmp.name).read_text(encoding="utf-8")
    # Clean border around PyVis iframe
    styled_html = html.replace(
        "<body>",
        "<body style='margin:0;background:#0F172A;overflow:hidden;'>",
    )
    components.html(styled_html, height=height + 12, scrolling=False)


# ==================== SIDEBAR STATUS & PRESENTATION CONTEXT ====================
def render_sidebar_status() -> dict | None:
    with st.sidebar:
        st.markdown("### :material/shield: AML Polyglot BI")
        st.caption("MongoDB 7 · Neo4j 5 GDS · FastAPI")
        try:
            health = fetch_json("/health")
            m_ok = health.get("mongodb") == "ok"
            n_ok = health.get("neo4j") == "ok"
            st.markdown(
                f"{':green-badge[MongoDB online]' if m_ok else ':red-badge[MongoDB offline]'} "
                f"{':blue-badge[Neo4j online]' if n_ok else ':red-badge[Neo4j offline]'}"
            )
            if st.button("Refresh live data", icon=":material/refresh:", width="stretch"):
                fetch_json.clear()
                st.rerun()
            return health
        except Exception as exc:
            st.error(f"API unreachable at `{API_URL}`", icon=":material/error:")
            st.caption(str(exc))
            if st.button("Retry connection", icon=":material/refresh:", width="stretch"):
                fetch_json.clear()
                st.rerun()
            return None


# ==================== PAGE 0: PROJECT OVERVIEW (PRESENTATION MODE) ====================
def page_overview():
    st.title(":material/architecture: AML polyglot persistence platform")
    st.caption(
        "Unified Business Intelligence & Graph Intelligence architecture combining MongoDB 7 and Neo4j 5 (+ APOC & GDS) "
        "across IBM AML HI-Small, SAML-D cross-border flows, and ISO-4217 FX normalization."
    )

    try:
        data = fetch_json("/kpis/overview")
        ov = data["snapshot"]["overall"]
        with st.container(horizontal=True):
            st.metric("Unified transactions", f"{ov['total_transactions']:,}", "100% laundering retained", border=True)
            st.metric("Laundering alerts", f"{ov['laundering_transactions']:,}", f"{ov['laundering_transactions']/ov['total_transactions']*100:.2f}% alert rate", delta_color="inverse", border=True)
            st.metric("Normalized USD flow", f"${ov['total_volume_usd']/1e9:,.2f}B", "163 FX currencies", border=True)
            st.metric("Graph accounts", "640,703", "658,394 weighted edges", border=True)
            st.metric("Index speedup", "772.8×", "3,091ms → 4ms IXSCAN", border=True)
    except Exception:
        st.warning("Live KPI summary unavailable while API is offline.", icon=":material/warning:")

    st.subheader("Polyglot architecture at a glance")
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown("**:material/database: 1. Raw & streaming ETL**")
            st.caption("Hassine · Python + Pandas")
            st.markdown(
                "- `14.58M` raw rows → `1.0M` stratified slice\n"
                "- `370` parsed `HI-Small_Patterns.txt` cases\n"
                "- `25` currency names → ISO-4217 + BTC\n"
                "- Docker Compose + `mongodump/restore`"
            )
        with c2:
            st.markdown("**:material/table_chart: 2. Document BI engine**")
            st.caption("Bess · MongoDB 7.0 (CP)")
            st.markdown(
                "- Embedded `accounts` & `laundering_cases`\n"
                "- Referenced `transactions` + Time-Series\n"
                "- `$jsonSchema` validation + full CRUD\n"
                "- 9 pipelines (`$lookup`, `$facet`, `$out`)"
            )
        with c3:
            st.markdown("**:material/hub: 3. Graph intelligence**")
            st.caption("Mouadh · Neo4j 5 + GDS (ACID)")
            st.markdown(
                "- 6-step model + reified `:Transaction`\n"
                "- 10 Cypher AML queries (3–5 hop cycles)\n"
                "- GDS PageRank, WCC (`64K`), Louvain (`0.962`)\n"
                "- Neo4j Bloom defense perspective"
            )
        with c4:
            st.markdown("**:material/speed: 4. API, benchmarks & UI**")
            st.caption("Badr · FastAPI + Streamlit")
            st.markdown(
                "- PyMongo + Neo4j Bolt unified bridge\n"
                "- Account 360° polyglot drill-down\n"
                "- Head-to-head traversal & rollup suite\n"
                "- `pytest` 4/4 ETL = Mongo = Neo4j parity"
            )

    st.subheader("Course coverage & 'Un Plus' differentiators")
    col_l, col_r = st.columns(2)
    with col_l:
        with st.container(border=True):
            st.markdown("**Core syllabus (Chapters 1–5)**")
            st.markdown(
                ":blue-badge[Ch. 1 · 3Vs & ACID vs CP/BASE] "
                ":blue-badge[Ch. 2 · Embed vs Ref & Sharding] "
                ":blue-badge[Ch. 3 · CRUD & mongodump] "
                ":blue-badge[Ch. 4 · 9 Aggregation Pipelines] "
                ":blue-badge[Ch. 5 · 6-Step Graph, Reification & Bolt]"
            )
            st.caption("Every syllabus requirement is backed by runnable scripts and verified outputs in the repository.")
    with col_r:
        with st.container(border=True):
            st.markdown("**'Un Plus' differentiators**")
            st.markdown(
                ":green-badge[Time-Series Collection] "
                ":green-badge[$jsonSchema Enforcement] "
                ":green-badge[explain() 772.8× Proof] "
                ":violet-badge[GDS PageRank · WCC · Louvain] "
                ":orange-badge[Live Polyglot Benchmark & UI]"
            )
            st.caption("Use the left navigation to walk through each live database engine during the defense.")


# ==================== PAGE 1: EXECUTIVE AML KPIs (MONGODB) ====================
def page_executive_kpis():
    st.title(":material/monitoring: Executive AML KPIs")
    st.caption("Powered by Bess's MongoDB 7 materialized pipelines (`bi_kpi_snapshots`, `$lookup` FX, `$hour` velocity, `$facet`, `$out`).")

    with st.spinner("Loading MongoDB BI snapshots..."):
        data = fetch_json("/kpis/overview")
        typo = fetch_json("/kpis/typologies")

    ov = data["snapshot"]["overall"]
    df_hr = pd.DataFrame(data["hourly_velocity"]).sort_values("hour")
    hr_spark = df_hr["laundering_count"].tolist() if not df_hr.empty else None
    vol_spark = [round(v / 1e9, 2) for v in df_hr["total_usd"].tolist()] if not df_hr.empty else None

    with st.container(horizontal=True):
        st.metric(
            "Total transactions",
            f"{ov['total_transactions']:,}",
            "500K IBM · 500K SAML-D",
            border=True,
        )
        st.metric(
            "Laundering alerts",
            f"{ov['laundering_transactions']:,}",
            f"{ov['laundering_transactions']/ov['total_transactions']*100:.2f}% rate",
            delta_color="inverse",
            chart_data=hr_spark,
            chart_type="line",
            border=True,
        )
        st.metric(
            "Total USD volume",
            f"${ov['total_volume_usd']/1e9:,.2f}B",
            "FX-normalized",
            chart_data=vol_spark,
            chart_type="bar",
            border=True,
        )
        st.metric(
            "Illicit USD volume",
            f"${ov['laundering_volume_usd']/1e6:,.1f}M",
            f"{ov['laundering_volume_usd']/ov['total_volume_usd']*100:.2f}% of total",
            delta_color="inverse",
            border=True,
        )

    # Row 1: Payment format + Hourly velocity
    col_a, col_b = st.columns(2)
    with col_a:
        with st.container(border=True):
            st.markdown("**Payment format exposure (`$lookup` FX)**")
            metric_choice = st.segmented_control(
                "Payment format metric",
                options=["Total USD", "Laundering rate (%)"],
                default="Total USD",
                label_visibility="collapsed",
            )
            df_pf = pd.DataFrame(data["payment_formats"]).head(10)
            y_col = "total_usd" if metric_choice == "Total USD" else "laundering_rate_pct"
            fig = px.bar(
                df_pf,
                x="payment_format",
                y=y_col,
                color="laundering_rate_pct",
                color_continuous_scale=["#1E3A8A", "#60A5FA", "#F87171"],
                labels={
                    "payment_format": "",
                    "total_usd": "Volume (USD)",
                    "laundering_rate_pct": "Rate (%)",
                },
            )
            st.plotly_chart(style_fig(fig), key="pf_chart")

    with col_b:
        with st.container(border=True):
            st.markdown("**Hourly laundering velocity bursts (`$project $hour`)**")
            fig2 = go.Figure()
            fig2.add_trace(
                go.Scatter(
                    x=df_hr["hour"],
                    y=df_hr["laundering_count"],
                    mode="lines+markers",
                    name="Alerts / hour",
                    line=dict(color="#F87171", width=2.5),
                    fill="tozeroy",
                    fillcolor="rgba(248, 113, 113, 0.14)",
                )
            )
            fig2.update_xaxes(title="Hour (UTC)", dtick=4)
            fig2.update_yaxes(title="Alerts")
            st.plotly_chart(style_fig(fig2, height=372), key="hr_chart")

    # Row 2: Corridors + Typologies
    col_c, col_d = st.columns(2)
    with col_c:
        with st.container(border=True):
            st.markdown("**Highest-risk cross-border corridors (SAML-D)**")
            df_corr = pd.DataFrame(data["corridor_risk"]).head(10)
            fig3 = px.bar(
                df_corr,
                x="laundering_rate_pct",
                y="corridor",
                orientation="h",
                color="laundering_count",
                color_continuous_scale=["#38BDF8", "#FB923C", "#F87171"],
                labels={
                    "corridor": "",
                    "laundering_rate_pct": "Laundering rate (%)",
                    "laundering_count": "Alerts",
                },
            )
            fig3.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig3, height=372), key="corr_chart")

    with col_d:
        with st.container(border=True):
            st.markdown("**Laundering typology breakdown**")
            src_tab = st.segmented_control(
                "Typology dataset",
                options=["SAML-D typologies", "IBM pattern cases"],
                default="SAML-D typologies",
                label_visibility="collapsed",
            )
            if src_tab == "SAML-D typologies":
                df_typ = pd.DataFrame(typo["saml_typologies"]).head(10)
                fig4 = px.bar(
                    df_typ,
                    x="typology",
                    y="tx_count",
                    color="total_usd",
                    color_continuous_scale=["#0EA5E9", "#A78BFA"],
                    labels={"typology": "", "tx_count": "Alerts", "total_usd": "Volume (USD)"},
                )
                st.plotly_chart(style_fig(fig4), key="typ_chart")
            else:
                df_pat = pd.DataFrame(typo["ibm_patterns"])
                fig4 = px.bar(
                    df_pat,
                    x="pattern_type",
                    y="case_count",
                    color="total_usd",
                    color_continuous_scale=["#34D399", "#60A5FA"],
                    labels={"pattern_type": "", "case_count": "Cases", "total_usd": "Volume (USD)"},
                )
                st.plotly_chart(style_fig(fig4), key="pat_chart")

    # Row 3: Top high-risk banks table with rich column_config
    with st.container(border=True):
        st.subheader("Top high-risk originating banks (IBM AML)")
        df_banks = pd.DataFrame(data["bank_risk"])
        st.dataframe(
            df_banks,
            hide_index=True,
            column_config={
                "bank_id": st.column_config.TextColumn("Bank ID", pinned=True),
                "tx_count": st.column_config.NumberColumn("Total txns", format="%d"),
                "laundering_count": st.column_config.NumberColumn("Laundering txns", format="%d"),
                "laundering_rate_pct": st.column_config.ProgressColumn(
                    "Laundering rate (%)", min_value=0, max_value=float(df_banks["laundering_rate_pct"].max() or 10), format="%.2f%%"
                ),
                "total_usd": st.column_config.NumberColumn("Total USD", format="$%,.2f"),
                "laundering_usd": st.column_config.NumberColumn("Laundering USD", format="$%,.2f"),
            },
        )


# ==================== PAGE 2: FRAUD RING EXPLORER (NEO4J + GDS) ====================
def page_fraud_rings():
    st.title(":material/hub: Fraud ring explorer")
    st.caption("Powered by Mouadh's Neo4j 5 Cypher detection rules and Graph Data Science (PageRank, WCC, Louvain modularity 0.9624).")

    with st.spinner("Querying Neo4j graph intelligence..."):
        rings = fetch_json("/graph/rings?limit=20")

    cases_df = pd.DataFrame(rings["cases"])

    # Interactive Ground-Truth Case Viewer
    with st.container(border=True):
        st.subheader("Ground-truth laundering case subgraph")
        pattern_types = sorted(cases_df["pattern_type"].unique().tolist())
        selected_pat = st.pills("Filter by pattern typology", options=pattern_types, selection_mode="single")
        filtered_cases = cases_df[cases_df["pattern_type"] == selected_pat] if selected_pat else cases_df

        c_sel, c_meta = st.columns([2, 3])
        with c_sel:
            selected_case = st.selectbox(
                "Select a laundering case (from HI-Small_Patterns.txt)",
                options=filtered_cases["case_id"].tolist(),
                format_func=lambda cid: (
                    f"{cid} · {filtered_cases.loc[filtered_cases['case_id']==cid, 'pattern_type'].values[0]} "
                    f"(${filtered_cases.loc[filtered_cases['case_id']==cid, 'total_usd'].values[0]:,.0f})"
                ),
            )
        if selected_case:
            cg = fetch_json(f"/graph/case/{selected_case}")
            with c_meta:
                st.space("small")
                st.markdown(
                    f":red-badge[{cg['pattern_type']}] "
                    f":blue-badge[{len(cg['nodes'])} accounts] "
                    f":violet-badge[{len(cg['edges'])} reified steps] "
                    f":gray-badge[{cg['pattern_detail']}]"
                )
            render_pyvis(cg["nodes"], cg["edges"], height=430)

    # GDS & Cypher Detection Tables with row selection -> Account 360°
    t1, t2, t3, t4 = st.tabs([
        ":material/stars: PageRank mules",
        ":material/groups: Louvain rings",
        ":material/cycle: 3-hop cycles",
        ":material/call_split: Fan-out hubs",
    ])

    with t1:
        st.caption("Select any row to inspect that mule account in Account 360°.")
        df_mules = pd.DataFrame(rings["top_mules_pagerank"])
        ev = st.dataframe(
            df_mules,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            column_config={
                "account_id": st.column_config.TextColumn("Account ID", pinned=True),
                "source": st.column_config.TextColumn("Source"),
                "entity": st.column_config.TextColumn("Owning entity"),
                "bank": st.column_config.TextColumn("Bank"),
                "pagerank": st.column_config.ProgressColumn(
                    "GDS PageRank", min_value=0, max_value=float(df_mules["pagerank"].max() or 20), format="%.4f"
                ),
                "wcc_id": st.column_config.NumberColumn("WCC ring", format="%d"),
                "louvain_community": st.column_config.NumberColumn("Louvain ID", format="%d"),
                "laundering_count": st.column_config.NumberColumn("Laundering txns", format="%d"),
            },
        )
        if ev.selection.rows:
            chosen = df_mules.iloc[ev.selection.rows[0]]["account_id"]
            st.session_state["selected_account_id"] = chosen
            st.success(f"Selected `{chosen}` — switch to **Account 360°** in the sidebar to inspect its full polyglot profile.", icon=":material/person_search:")

    with t2:
        df_comm = pd.DataFrame(rings["louvain_communities"])
        st.dataframe(
            df_comm,
            hide_index=True,
            column_config={
                "community_id": st.column_config.NumberColumn("Louvain community", format="%d", pinned=True),
                "members": st.column_config.NumberColumn("Total accounts", format="%d"),
                "suspicious_members": st.column_config.NumberColumn("Suspicious accounts", format="%d"),
                "laundering_txs": st.column_config.NumberColumn("Laundering txns", format="%d"),
                "suspicious_pct": st.column_config.ProgressColumn("Suspicious %", min_value=0, max_value=100, format="%.2f%%"),
            },
        )

    with t3:
        df_cyc = pd.DataFrame(rings["cycles"])
        st.dataframe(
            df_cyc,
            hide_index=True,
            column_config={
                "start_account": st.column_config.TextColumn("Origin account", pinned=True),
                "members": st.column_config.ListColumn("Cycle path (A → B → C → A)"),
                "total_usd": st.column_config.NumberColumn("Cycle USD flow", format="$%,.2f"),
            },
        )

    with t4:
        df_fo = pd.DataFrame(rings["fan_out"])
        st.dataframe(
            df_fo,
            hide_index=True,
            column_config={
                "account_id": st.column_config.TextColumn("Distributor account", pinned=True),
                "entity": st.column_config.TextColumn("Owning entity"),
                "bank": st.column_config.TextColumn("Bank"),
                "degree": st.column_config.NumberColumn("Suspicious targets", format="%d"),
                "total_usd": st.column_config.NumberColumn("Distributed USD", format="$%,.2f"),
            },
        )


# ==================== PAGE 3: ACCOUNT 360° DRILL-DOWN (POLYGLOT) ====================
def page_account_360():
    st.title(":material/person_search: Account 360° polyglot drill-down")
    st.caption("Real-time join across MongoDB (embedded entity/bank + transaction ledger) and Neo4j (GDS risk scores + 1-hop ego network).")

    rings = fetch_json("/graph/rings?limit=10")
    quick_picks = [m["account_id"] for m in rings["top_mules_pagerank"][:8]]
    default_acc = st.session_state.get("selected_account_id", quick_picks[0] if quick_picks else "")

    with st.container(border=True):
        c_pick, c_input = st.columns([2, 2])
        with c_pick:
            picked = st.selectbox(
                "Quick-pick a top suspicious mule hub",
                options=quick_picks,
                index=quick_picks.index(default_acc) if default_acc in quick_picks else 0,
            )
        with c_input:
            acc_id = st.text_input("Or enter any account ID", value=default_acc if default_acc not in quick_picks and default_acc else picked)

    if not acc_id:
        st.info("Select or enter an account ID above.", icon=":material/info:")
        return

    try:
        with st.spinner(f"Fetching polyglot profile for {acc_id}..."):
            a360 = fetch_json(f"/account/{acc_id.strip()}")
    except Exception as exc:
        st.error(f"Account `{acc_id}` not found or API error: {exc}", icon=":material/error:")
        return

    mp = a360.get("mongodb_profile") or {}
    gds = a360.get("neo4j_gds_profile") or {}
    tx_stats = mp.get("tx_stats") or {}

    # Top Polyglot Metric Strip
    with st.container(horizontal=True):
        st.metric("GDS PageRank", f"{(gds.get('pagerank') or 0):.4f}", "Neo4j centrality", border=True)
        st.metric("Louvain community", str(gds.get("louvain_community", "N/A")), f"WCC ring #{gds.get('wcc_id', 'N/A')}", border=True)
        st.metric("Laundering alerts", f"{tx_stats.get('laundering_count', 0):,}", "MongoDB tx_stats", delta_color="inverse", border=True)
        st.metric("Outbound / Inbound", f"{tx_stats.get('out_count', 0):,} / {tx_stats.get('in_count', 0):,}", mp.get("source", "N/A"), border=True)

    # Structured Side-by-Side Profile Cards (no raw JSON wall!)
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("**:material/database: MongoDB embedded account document**")
            bank = mp.get("bank") or {}
            entity = mp.get("entity") or {}
            flags = mp.get("risk_flags") or []
            st.markdown(
                f"- **Account ID**: `{mp.get('account_id', acc_id)}`\n"
                f"- **Owning entity**: {entity.get('entity_name', 'N/A')} (`{entity.get('entity_type', 'N/A')}`)\n"
                f"- **Custody bank**: {bank.get('bank_name', 'N/A')} (`{bank.get('bank_id', 'N/A')}`)\n"
                f"- **Jurisdiction**: {mp.get('country') or 'IBM Global Network'}"
            )
            if flags:
                st.markdown(" ".join(f":red-badge[{f}]" for f in flags))
            else:
                st.markdown(":green-badge[NO RISK FLAGS]")

    with right:
        with st.container(border=True):
            st.markdown("**:material/hub: Neo4j graph & GDS intelligence**")
            susp_badge = ":red-badge[SUSPICIOUS NODE]" if gds.get("is_suspicious") else ":green-badge[NORMAL NODE]"
            st.markdown(susp_badge)
            st.markdown(
                f"- **PageRank score**: `{(gds.get('pagerank') or 0):.4f}`\n"
                f"- **WCC ring ID**: `{gds.get('wcc_id', 'N/A')}`\n"
                f"- **Louvain collusion cluster**: `{gds.get('louvain_community', 'N/A')}`\n"
                f"- **1-hop counterparties shown**: `{max(0, len(a360['ego_graph']['nodes']) - 1)}`"
            )

    # Interactive 1-Hop Ego Graph
    with st.container(border=True):
        st.subheader("1-hop counterparty ego network (Neo4j)")
        st.caption("Gold = focus account · Red = suspicious counterparty / laundering flow · Blue = normal counterparty")
        render_pyvis(a360["ego_graph"]["nodes"], a360["ego_graph"]["edges"], height=410)

    # Recent MongoDB Transactions Ledger
    with st.container(border=True):
        st.subheader("Recent transactions ledger (MongoDB IXSCAN)")
        txs = a360.get("recent_transactions") or []
        if not txs:
            st.info("No recent transactions found in MongoDB.", icon=":material/info:")
        else:
            df_tx = pd.DataFrame(txs)
            cols = [c for c in ["timestamp", "tx_id", "from_account", "to_account", "amount_usd", "payment_currency", "payment_format", "is_laundering", "laundering_type"] if c in df_tx.columns]
            st.dataframe(
                df_tx[cols],
                hide_index=True,
                column_config={
                    "timestamp": st.column_config.TextColumn("Timestamp (UTC)"),
                    "tx_id": st.column_config.TextColumn("Tx ID"),
                    "from_account": st.column_config.TextColumn("From"),
                    "to_account": st.column_config.TextColumn("To"),
                    "amount_usd": st.column_config.NumberColumn("Amount (USD)", format="$%,.2f"),
                    "payment_currency": st.column_config.TextColumn("FX"),
                    "payment_format": st.column_config.TextColumn("Format"),
                    "is_laundering": st.column_config.CheckboxColumn("Laundering"),
                    "laundering_type": st.column_config.TextColumn("Typology"),
                },
            )


# ==================== PAGE 4: BENCHMARKS & OPTIMIZATION PROOFS ====================
def page_benchmarks():
    st.title(":material/speed: Benchmarks & optimization proofs")
    st.caption("Quantitative evidence justifying Polyglot Persistence: MongoDB compound indexing (`explain()`), head-to-head traversals & rollups, and Neo4j `PROFILE`.")

    # Section 1: MongoDB explain("executionStats") Proof (Bess's Pillar)
    st.subheader("MongoDB compound index proof — explain('executionStats')")
    df_idx = pd.DataFrame([
        {"Query": "Q1 · Account alert", "Before (COLLSCAN ms)": 3091, "After (IXSCAN ms)": 4, "Docs before": 1000000, "Docs after": 13, "Speedup": "772.8×"},
        {"Query": "Q2 · Bank >$1k", "Before (COLLSCAN ms)": 1262, "After (IXSCAN ms)": 4, "Docs before": 1000000, "Docs after": 17, "Speedup": "315.5×"},
        {"Query": "Q3 · Cross-border", "Before (COLLSCAN ms)": 1110, "After (IXSCAN ms)": 3, "Docs before": 1000000, "Docs after": 50, "Speedup": "370.0×"},
    ])
    c_i1, c_i2 = st.columns([3, 2])
    with c_i1:
        with st.container(border=True):
            st.markdown("**COLLSCAN vs. IXSCAN latency (1,000,000 docs)**")
            fig_idx = go.Figure(data=[
                go.Bar(name="Before (COLLSCAN)", x=df_idx["Query"], y=df_idx["Before (COLLSCAN ms)"], marker_color="#F87171"),
                go.Bar(name="After (IXSCAN)", x=df_idx["Query"], y=df_idx["After (IXSCAN ms)"], marker_color="#34D399"),
            ])
            fig_idx.update_layout(barmode="group", yaxis_title="Latency (ms)")
            st.plotly_chart(style_fig(fig_idx, height=310), key="idx_chart")
    with c_i2:
        with st.container(border=True):
            st.markdown("**Before / after summary**")
            st.dataframe(
                df_idx,
                hide_index=True,
                column_config={
                    "Before (COLLSCAN ms)": st.column_config.NumberColumn("Before", format="%d ms"),
                    "After (IXSCAN ms)": st.column_config.NumberColumn("After", format="%d ms"),
                    "Docs before": st.column_config.NumberColumn("Docs (before)", format="%d"),
                    "Docs after": st.column_config.NumberColumn("Docs (after)", format="%d"),
                },
            )

    # Section 2: Head-to-Head Polyglot Benchmarks (Badr's Pillar)
    st.subheader("Head-to-head MongoDB vs. Neo4j benchmark suite")
    try:
        bm = fetch_json("/benchmarks/results")
    except Exception:
        st.warning("Run `python benchmarks/run_benchmarks.py` first to generate benchmark results.", icon=":material/warning:")
        return

    df_bm = pd.DataFrame(bm["benchmarks"])
    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.markdown("**Multi-hop reachability (2, 3, 4 hops)**")
            df_t = df_bm[df_bm["category"] == "Multi-Hop Traversal"].copy()
            df_t["short_label"] = df_t["workload"].str.extract(r"^(\d+-Hop)")[0]
            fig_t = go.Figure(data=[
                go.Bar(name="MongoDB ($graphLookup)", x=df_t["short_label"], y=df_t["mongodb_ms"], marker_color="#34D399"),
                go.Bar(name="Neo4j (Cypher)", x=df_t["short_label"], y=df_t["neo4j_ms"], marker_color="#60A5FA"),
            ])
            fig_t.update_layout(barmode="group", yaxis_title="Median latency (ms)")
            st.plotly_chart(style_fig(fig_t, height=310), key="bm_trav")
            st.caption("Neo4j stays virtually flat (30.5 → 31.6 ms) across 2→4 hops while exploring up to 1,366 distinct accounts without limit guardrails.")

    with col2:
        with st.container(border=True):
            st.markdown("**Full-dataset analytical rollups**")
            df_r = df_bm[df_bm["category"] == "Analytical Rollup"].copy()
            df_r["short_label"] = ["1M txns by source", "Top-10 banks (500K)"][: len(df_r)]
            fig_r = go.Figure(data=[
                go.Bar(name="MongoDB ($group)", x=df_r["short_label"], y=df_r["mongodb_ms"], marker_color="#34D399"),
                go.Bar(name="Neo4j (Cypher)", x=df_r["short_label"], y=df_r["neo4j_ms"], marker_color="#60A5FA"),
            ])
            fig_r.update_layout(barmode="group", yaxis_title="Median latency (ms)")
            st.plotly_chart(style_fig(fig_r, height=310), key="bm_roll")
            st.caption("Pre-aggregating edges in Neo4j & materializing KPIs via MongoDB $out (<4 ms reads) delivers optimal polyglot performance.")

    with st.container(border=True):
        st.markdown("**Raw benchmark measurements**")
        st.dataframe(
            df_bm,
            hide_index=True,
            column_config={
                "mongodb_ms": st.column_config.NumberColumn("MongoDB (ms)", format="%.2f ms"),
                "neo4j_ms": st.column_config.NumberColumn("Neo4j (ms)", format="%.2f ms"),
                "speedup_factor": st.column_config.NumberColumn("Factor", format="%.2f×"),
                "mongo_metric": st.column_config.NumberColumn("MongoDB count", format="%d"),
                "neo4j_metric": st.column_config.NumberColumn("Neo4j count", format="%d"),
            },
        )


# ==================== MULTIPAGE NAVIGATION ====================
health = render_sidebar_status()

nav = st.navigation({
    "Presentation": [
        st.Page(page_overview, title="Project overview", icon=":material/architecture:", default=True),
    ],
    "Live AML intelligence": [
        st.Page(page_executive_kpis, title="Executive KPIs", icon=":material/monitoring:"),
        st.Page(page_fraud_rings, title="Fraud ring explorer", icon=":material/hub:"),
        st.Page(page_account_360, title="Account 360°", icon=":material/person_search:"),
        st.Page(page_benchmarks, title="Benchmarks & proofs", icon=":material/speed:"),
    ],
})

if health is None and nav.title != "Project overview":
    st.error("Start the FastAPI bridge (`python -m uvicorn api.main:app --port 8000`) to load live database views.", icon=":material/error:")
else:
    nav.run()
