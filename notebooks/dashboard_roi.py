import streamlit as st
import pandas as pd
import json
from pathlib import Path

st.set_page_config(page_title="Citibike ROI Dashboard", page_icon="🚲", layout="wide")

BASE_DIR      = Path(__file__).parent.parent / "dados" / "gold" / "roi"
SUMMARY_PATH  = BASE_DIR / "roi_summary.json"
STATIONS_PATH = BASE_DIR / "roi_station_kpis.parquet"


def br(value, decimals=2):
    """Formata valor monetário no padrão brasileiro: ponto = milhar, vírgula = decimal."""
    formatted = f"{value:,.{decimals}f}"
    parts = formatted.split(".")
    integer_part = parts[0].replace(",", ".")
    decimal_part = parts[1] if len(parts) > 1 else ""
    if decimals == 0:
        return f"${integer_part}"
    return f"${integer_part},{decimal_part}"


def br_num(value, decimals=0):
    """Formata número (sem $) no padrão brasileiro."""
    formatted = f"{value:,.{decimals}f}"
    parts = formatted.split(".")
    integer_part = parts[0].replace(",", ".")
    decimal_part = parts[1] if len(parts) > 1 else ""
    if decimals == 0:
        return integer_part
    return f"{integer_part},{decimal_part}"


@st.cache_data
def load_data():
    with open(SUMMARY_PATH, encoding="utf-8") as f:
        summary = json.load(f)
    df = pd.read_parquet(STATIONS_PATH)
    return summary, df


summary, df_stations = load_data()

# ── Header ──────────────────────────────────────────────────────────────────
st.title("🚲 Citibike NYC — Motor de ROI")
p = summary["params_used"]
st.caption(
    f"Val set: {p['val_start']} → {p['val_end']}  |  "
    f"Modelo: GBT v1_dev (F1={p['model_f1']})  |  "
    f"Gerado: {summary.get('generated_at', '')[:10]}"
)

# ── KPI Cards ───────────────────────────────────────────────────────────────
st.subheader("KPIs de Eficiência Logística")
st.caption("Valores em dólares americanos — formato brasileiro: ponto = separador de milhar, vírgula = decimal (ex: $7.241,02 = sete mil duzentos e quarenta e um dólares)")
c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Taxa de Ruptura de Estoque",
    f"{summary['kpi_stockout_rate_pct']:.2f}%".replace(".", ","),
    help="% janelas 30min com alerta CRITICAL (|net_flow| ≥ 3 bikes)",
)
c2.metric(
    "Custo Rebalanceamento / Viagem",
    br(summary['kpi_rebalance_cost_per_trip_usd'], 4),
    help="Custo total de despachos ÷ total viagens previstas",
)
c3.metric(
    "Receita Potencial Recuperada",
    br(summary['kpi_recovered_revenue_usd'], 0),
    delta=f"-{br(summary['kpi_potential_lost_revenue_usd'] - summary['kpi_recovered_revenue_usd'], 0)} ainda em risco",
    delta_color="inverse",
    help="Receita estimada de viagens salvas pelo modelo",
)
c4.metric(
    "Rotatividade do Ativo",
    f"{summary['kpi_asset_turnover_trips_per_bike_per_day']:.3f}".replace(".", ","),
    help="Viagens / bike / dia no período de validação",
)

st.divider()

# ── Resumo Financeiro ────────────────────────────────────────────────────────
st.subheader("Resumo Financeiro — Com Modelo vs Sem Modelo")
col_a, col_b, col_c = st.columns(3)

with col_a:
    st.markdown("##### Com Modelo (Planejado)")
    st.markdown(f"Custo total: **{br(summary['meta_cost_with_model_usd'], 2)}**")
    st.markdown(f"Receita recuperada: **{br(summary['kpi_recovered_revenue_usd'], 2)}**")
    st.markdown(
        f"Despachos: **{br_num(summary['meta_n_critical_alerts_h1'])}** "
        f"× {br(p['custo_caminhao_planejado_usd'], 2)}"
    )

with col_b:
    st.markdown("##### Sem Modelo (Reativo)")
    st.markdown(f"Custo total: **{br(summary['meta_cost_without_model_usd'], 2)}**")
    st.markdown(f"Receita em risco: **{br(summary['kpi_potential_lost_revenue_usd'], 2)}**")
    st.markdown(
        f"Despachos: **{br_num(summary['meta_n_critical_alerts_h1'])}** "
        f"× {br(p['custo_caminhao_emergencia_usd'], 2)}"
    )

with col_c:
    st.markdown("##### Ganho do Modelo")
    st.markdown(f"Economia em despachos: **{br(summary['meta_savings_rebalance_usd'], 2)}**")
    st.markdown(
        f"TPs estimados: **{br_num(int(summary['meta_n_true_positives_estimated']))}** alertas corretos"
    )
    st.markdown(
        f"Viagens salvas est.: **{br_num(int(summary['meta_trips_saved_estimated']))}**"
    )

st.divider()

# ── Top 20 Estações ──────────────────────────────────────────────────────────
st.subheader("Top 20 Estações — Maior Impacto no ROI")
top20 = (
    df_stations.nlargest(20, "roi_liquido_usd")[
        [
            "station_name", "popularity_tier", "n_critical_alerts",
            "custo_rebalanceamento_usd", "receita_recuperada_usd",
            "roi_liquido_usd", "roi_pct",
        ]
    ].rename(
        columns={
            "station_name":              "Estação",
            "popularity_tier":           "Tier",
            "n_critical_alerts":         "Alertas CRITICAL",
            "custo_rebalanceamento_usd": "Custo (US$)",
            "receita_recuperada_usd":    "Receita Rec. (US$)",
            "roi_liquido_usd":           "ROI Líquido (US$)",
            "roi_pct":                   "ROI (%)",
        }
    )
)

def fmt_br(val):
    return f"${val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

st.dataframe(
    top20.style.format(
        {
            "Custo (US$)":        fmt_br,
            "Receita Rec. (US$)": fmt_br,
            "ROI Líquido (US$)":  fmt_br,
            "ROI (%)":            lambda v: f"{v:.1f}%".replace(".", ","),
        }
    ),
    use_container_width=True,
    height=450,
)

st.divider()

# ── Gráficos ─────────────────────────────────────────────────────────────────
col1, col2 = st.columns(2)

with col1:
    st.subheader("Alertas CRITICAL por Tier")
    tier_df = (
        df_stations.groupby("popularity_tier", as_index=False)["n_critical_alerts"]
        .sum()
        .rename(columns={"n_critical_alerts": "Alertas CRITICAL", "popularity_tier": "Tier"})
        .set_index("Tier")
    )
    st.bar_chart(tier_df)

with col2:
    st.subheader("Top 30 Estações — Volume de Alertas")
    top30_bar = (
        df_stations.nlargest(30, "n_critical_alerts")
        .set_index("station_name")[["n_critical_alerts"]]
        .rename(columns={"n_critical_alerts": "Alertas CRITICAL"})
    )
    st.bar_chart(top30_bar)

st.divider()
st.caption(
    "Fontes: Notebook 06 (GBT v1_dev) + Notebook 07 (ROI Engine) | "
    "Custo rebalanceamento: Duncan W., Towards Data Science, fev 2021 | "
    "Preços Citibike: site oficial Lyft/Citibike, mai 2026"
)
