"""Kavach-PQ Interactive Offline Decision-Support Dashboard (TRL-3 Local Proof-of-Concept)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Allow running directly via `streamlit run app.py` without prior editable install
_SRC_PATH = Path(__file__).resolve().parent / "src"
if str(_SRC_PATH) not in sys.path:
    sys.path.insert(0, str(_SRC_PATH))

from kavach_pq import __trl__, __version__
from kavach_pq.crypto import get_provider, list_algorithms, load_custom_provider_from_file, oqs_available
from kavach_pq.reporting.playbook import generate_migration_playbook_markdown, results_to_csv
from kavach_pq.sim.engine import CPU_SCALE_FACTORS, SimulationConfig, run_tactical_simulation
from kavach_pq.sim.ew_channel import EWChannelConfig
from kavach_pq.sim.metrics import compare_algorithms, run_loss_sensitivity_sweep
from kavach_pq.topologies.profiles import TACTICAL_PROFILES, build_tactical_graph, get_profile


st.set_page_config(
    page_title="Kavach-PQ | Tactical PQC Migration Simulator",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("Kavach-PQ: Tactical PQC Migration Simulator")
st.caption(
    f"TRL-3 Local Software Proof-of-Concept (v{__version__})  |  Air-Gapped Digital Twin  |  "
    f"Native liboqs active: {'Yes' if oqs_available() else 'No (Using live pure-Python FIPS 203/204 + Cryptography + NIST spec fallback)'}"
)

with st.sidebar:
    st.header("1. Tactical Link Profile")
    profile_key = st.selectbox(
        "Preset Profile",
        options=list(TACTICAL_PROFILES.keys()),
        format_func=lambda k: TACTICAL_PROFILES[k].name,
    )
    base_profile = get_profile(profile_key)

    bitrate_kbps = st.number_input("Link Bitrate (kbps)", min_value=2.4, max_value=20000.0, value=base_profile.bitrate_bps / 1000.0, step=4.8)
    mtu_bytes = st.slider("Frame / MTU Size (Bytes)", min_value=128, max_value=1500, value=base_profile.mtu_bytes, step=32)
    rtt_ms = st.number_input("Nominal RTT Delay (ms)", min_value=5.0, max_value=1500.0, value=float(base_profile.rtt_ms), step=10.0)
    num_nodes = st.slider("Network Nodes", min_value=4, max_value=48, value=base_profile.num_nodes, step=2)

    active_profile = replace(
        base_profile,
        bitrate_bps=int(bitrate_kbps * 1000),
        mtu_bytes=int(mtu_bytes),
        rtt_ms=float(rtt_ms),
        num_nodes=int(num_nodes),
    )

    st.header("2. EW & Re-Keying Stress")
    mean_loss_pct = st.slider("Gilbert-Elliott Mean Burst Loss (%)", 0, 40, 8, 1)
    burst_corr = st.slider("Burst Correlation (State Persistence)", 0.0, 0.90, 0.70, 0.05)
    jam_duty_pct = st.slider("Periodic RF Jamming Duty Cycle (%)", 0, 60, 10, 5)
    revoked_nodes = st.slider("Emergency Revoked Nodes", 0, max(1, num_nodes - 2), 1)
    cpu_target = st.selectbox("Target Radio Processor Scaling", list(CPU_SCALE_FACTORS.keys()), index=list(CPU_SCALE_FACTORS.keys()).index(base_profile.target_cpu_profile))
    num_trials = st.slider("Monte Carlo Trials", 10, 100, 30, 5)
    seed = st.number_input("Deterministic Seed", min_value=1, max_value=99999, value=42)

    st.header("3. Algorithms & Plugin")
    default_algs = ["X25519", "RSA-2048", "ML-KEM-768", "Hybrid-X25519-ML-KEM-768", "ML-KEM-1024", "ML-DSA-65", "SLH-DSA-SHA2-128s"]
    selected_algs = st.multiselect("Schemes to Benchmark", options=list_algorithms(), default=default_algs)
    use_sample_plugin = st.checkbox("Include Sample Indigenous Plugin (`sample_custom_cipher.py`)", value=True)

if not selected_algs:
    st.warning("Select at least one cryptographic scheme in the sidebar.")
    st.stop()

ew_cfg = EWChannelConfig(
    mean_loss_rate=mean_loss_pct / 100.0,
    burst_correlation=float(burst_corr),
    jamming_duty_cycle=jam_duty_pct / 100.0,
)
sim_cfg = SimulationConfig(
    num_trials=int(num_trials),
    seed=int(seed),
    ew_config=ew_cfg,
    cpu_target=cpu_target,
    revoked_nodes=int(revoked_nodes),
)

with st.spinner("Running cryptographic benchmarks and SimPy discrete-event trials..."):
    summaries = compare_algorithms(active_profile, selected_algs, sim_config=sim_cfg)
    if use_sample_plugin:
        sample_path = Path(__file__).resolve().parent / "src" / "kavach_pq" / "examples" / "sample_custom_cipher.py"
        if sample_path.is_file():
            plug = load_custom_provider_from_file(sample_path)
            summaries.append(run_tactical_simulation(active_profile, plug, sim_config=sim_cfg))
            summaries.sort(key=lambda s: s.migration_readiness_score, reverse=True)

df = pd.DataFrame(
    [
        {
            "Algorithm": s.algorithm,
            "Execution Mode": s.execution_mode,
            "Wire Bytes": s.wire_bytes,
            "MTU Frames": s.fragments_per_handshake,
            "Avg Hops": s.avg_hops,
            "Survival (%)": round(s.handshake_survival_rate * 100.0, 1),
            "Mean Latency (ms)": s.mean_handshake_latency_ms,
            "P95 Latency (ms)": s.p95_handshake_latency_ms,
            "Re-Key Conv (ms)": s.rekey_convergence_ms,
            "Airtime (%)": s.airtime_utilization_pct,
            "MRS (0-100)": s.migration_readiness_score,
            "Readiness Band": s.readiness_band,
        }
        for s in summaries
    ]
)

col1, col2, col3, col4 = st.columns(4)
best_pqc = next((s for s in summaries if s.quantum_tier > 0), summaries[0])
col1.metric("Top Quantum-Safe Candidate", best_pqc.algorithm)
col2.metric("Top PQC Readiness Score", f"{best_pqc.migration_readiness_score:.1f} / 100")
col3.metric("Handshake Survival (EW)", f"{best_pqc.handshake_survival_rate * 100:.1f}%")
col4.metric("Re-Key Convergence", f"{best_pqc.rekey_convergence_ms:,.0f} ms")

tab_cmp, tab_sweep, tab_topo, tab_play = st.tabs(
    ["Side-by-Side Comparison", "Collapse Cliff Sweep (0-40% Loss)", "Tactical Topology", "Migration Playbook Export"]
)

with tab_cmp:
    st.dataframe(df, width="stretch", hide_index=True)
    c1, c2 = st.columns(2)
    with c1:
        fig_mrs = px.bar(
            df,
            x="MRS (0-100)",
            y="Algorithm",
            orientation="h",
            color="Readiness Band",
            title="Composite PQC Migration Readiness Score (0-100)",
        )
        fig_mrs.update_layout(yaxis={"categoryorder": "total ascending"}, xaxis_range=[0, 105])
        st.plotly_chart(fig_mrs, width="stretch")
    with c2:
        fig_lat = px.bar(
            df,
            x="Mean Latency (ms)",
            y="Algorithm",
            orientation="h",
            color="MTU Frames",
            title="Mean Multi-Hop Handshake Latency & MTU Fragmentation",
        )
        fig_lat.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig_lat, width="stretch")

with tab_sweep:
    sweep_algs = [a for a in ["X25519", "ML-KEM-768", "Hybrid-X25519-ML-KEM-768", "ML-DSA-65"] if a in selected_algs] or selected_algs[:4]
    sweep_rows = run_loss_sensitivity_sweep(
        profile=active_profile,
        algorithms=sweep_algs,
        loss_rates=[0.0, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40],
        jamming_duty_cycle=jam_duty_pct / 100.0,
        num_trials=max(15, int(num_trials)),
        seed=int(seed),
    )
    sweep_df = pd.DataFrame(sweep_rows)
    sweep_df["Survival (%)"] = sweep_df["handshake_survival_rate"] * 100.0
    fig_sweep = px.line(
        sweep_df,
        x="loss_rate_pct",
        y="Survival (%)",
        color="algorithm",
        markers=True,
        title="Handshake Survival Collapse Curve Across Burst Packet Loss (0% to 40%)",
        labels={"loss_rate_pct": "Gilbert-Elliott Mean Burst Packet Loss (%)", "Survival (%)": "Handshake Completion (%)"},
    )
    fig_sweep.update_layout(yaxis_range=[-5, 105])
    st.plotly_chart(fig_sweep, width="stretch")

with tab_topo:
    g = build_tactical_graph(active_profile, seed=int(seed))
    import networkx as nx

    pos = nx.spring_layout(g, seed=int(seed))
    edge_x, edge_y = [], []
    for u, v in g.edges():
        x0, y0 = pos[u]
        x1, y1 = pos[v]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

    fig_g = go.Figure()
    fig_g.add_trace(go.Scatter(x=edge_x, y=edge_y, mode="lines", line=dict(width=1, color="#94a3b8"), hoverinfo="none"))
    nx_x = [pos[n][0] for n in g.nodes()]
    nx_y = [pos[n][1] for n in g.nodes()]
    labels = [f"{g.nodes[n]['label']} ({g.nodes[n]['role']})" for n in g.nodes()]
    colors = ["#0f2942" if n == 0 else ("#1e4b7a" if g.nodes[n]["role"] == "relay" else "#0d9488") for n in g.nodes()]
    fig_g.add_trace(
        go.Scatter(
            x=nx_x,
            y=nx_y,
            mode="markers+text",
            text=[g.nodes[n]["label"] for n in g.nodes()],
            textposition="top center",
            hovertext=labels,
            marker=dict(size=14, color=colors),
        )
    )
    fig_g.update_layout(title=f"Tactical Mesh Graph: {active_profile.name} ({active_profile.num_nodes} Nodes)", showlegend=False, xaxis=dict(visible=False), yaxis=dict(visible=False))
    st.plotly_chart(fig_g, width="stretch")

with tab_play:
    md_text = generate_migration_playbook_markdown(active_profile, ew_cfg, summaries)
    csv_text = results_to_csv(summaries)
    st.download_button("Download Migration Playbook (.md)", data=md_text, file_name=f"playbook_{active_profile.key}.md", mime="text/markdown")
    st.download_button("Download Benchmark Metrics (.csv)", data=csv_text, file_name=f"metrics_{active_profile.key}.csv", mime="text/csv")
    st.markdown(md_text)
