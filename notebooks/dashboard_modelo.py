"""Dashboard interativo do modelo preditivo (Integrante 5).

Como rodar (no host, fora do container):
    pip install streamlit plotly pandas pyarrow
    streamlit run notebooks/dashboard_modelo.py
"""
import json
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# ============================================================
# Detecta se está rodando no host (macOS) ou no container (Linux)
# ============================================================
import sys
if sys.platform == 'darwin':
    BASE = Path('/Users/caiobarreto/Desktop/faculdade/laurita papai/citibike-bigdata')
else:
    BASE = Path('/home/jovyan/work')
DASH = BASE / 'dados' / 'gold' / 'dashboard'

st.set_page_config(
    page_title='Modelo Preditivo Citibike — Integrante 5',
    page_icon='🚲',
    layout='wide',
)

# ============================================================
# Carregar dados (cache)
# ============================================================
@st.cache_data
def load_kpis():
    return json.load(open(DASH / 'kpis.json'))

@st.cache_data
def load_comparison():
    return pd.DataFrame(json.load(open(DASH / 'comparison_results.json')))

@st.cache_data
def load_baselines():
    return pd.DataFrame(json.load(open(DASH / 'baselines_mae.json')))

@st.cache_data
def load_threshold_grid():
    return pd.DataFrame(json.load(open(DASH / 'threshold_grid.json')))

@st.cache_data
def load_mae_by_hour():
    return pd.read_parquet(DASH / 'mae_by_hour.parquet')

@st.cache_data
def load_mae_by_tier():
    return pd.read_parquet(DASH / 'mae_by_tier.parquet')

@st.cache_data
def load_top_stations():
    return pd.read_parquet(DASH / 'top_worst_stations.parquet')

@st.cache_data
def load_predictions_sample():
    return pd.read_parquet(DASH / 'sample_predictions.parquet')

@st.cache_data
def load_confidence_sample():
    return pd.read_parquet(DASH / 'confidence_sample.parquet')

@st.cache_data
def load_scatter():
    return pd.read_parquet(DASH / 'scatter_pred_vs_obs.parquet')

kpis = load_kpis()

# ============================================================
# Header
# ============================================================
st.title('🚲 Modelo Preditivo de Demanda — Citibike NYC')
st.markdown(f'**Frente:** Integrante 5 (Modelagem Preditiva) · **Modelo:** `{kpis["model_version"]}` · **Validação:** {kpis["window_min"][:10]} a {kpis["window_max"][:10]}')

st.markdown('---')

# ============================================================
# KPIs no topo (5 cards)
# ============================================================
col1, col2, col3, col4, col5 = st.columns(5)

col1.metric(
    'Predições geradas',
    f'{kpis["n_total"]:,}'.replace(',', '.'),
    help='Total de previsões na tabela gold/predictions. 2 horizontes (t+30min e t+1h).',
)
col2.metric(
    'Estações cobertas',
    f'{kpis["n_stations"]:,}'.replace(',', '.'),
    help='Estações distintas com predição.',
)
col3.metric(
    'Alertas CRITICAL',
    f'{kpis["pct_critical"]}%',
    f'{kpis["n_critical"]:,} eventos'.replace(',', '.'),
    help='% das janelas previstas em estado crítico.',
)
col4.metric(
    'MAE (target_dep_t1)',
    f'{kpis["mae_h1_dep"]:.3f}',
    help='Erro absoluto médio em partidas previstas 30min à frente.',
)
col5.metric(
    'Confidence mediana',
    f'{kpis["conf_p50"]:.3f}',
    help='Mediana de prediction_confidence (0=ruim, 1=ótimo).',
)

st.markdown('---')

# ============================================================
# Tabs
# ============================================================
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    '🏆 Comparação de algoritmos',
    '📊 GBT vs Baselines',
    '🔍 Análise segmentada',
    '⚠️ Threshold do alerta',
    '🎯 Predicted vs Observed',
    '🔮 Explorador de predições',
])

# ------------------------------------------------------------
# TAB 1 — Comparação de algoritmos
# ------------------------------------------------------------
with tab1:
    st.subheader('Comparação de 5 algoritmos (target_dep_t1)')
    st.markdown('Cada modelo treinado em uma SparkSession isolada, mesmo pipeline de features, mesmo split temporal.')

    cmp = load_comparison().sort_values('mae').reset_index(drop=True)
    cmp['rank'] = range(1, len(cmp) + 1)
    cmp = cmp[['rank', 'algorithm', 'mae', 'rmse', 'r2', 'train_time_s']]
    cmp.columns = ['#', 'Algoritmo', 'MAE', 'RMSE', 'R²', 'Tempo (s)']

    col_a, col_b = st.columns([1, 1.4])

    with col_a:
        st.dataframe(
            cmp.style.format({
                'MAE': '{:.4f}', 'RMSE': '{:.4f}', 'R²': '{:.4f}', 'Tempo (s)': '{:.1f}',
            }).background_gradient(subset=['MAE'], cmap='RdYlGn_r'),
            hide_index=True,
            use_container_width=True,
        )

        winner = cmp.iloc[0]['Algoritmo']
        gbt_rank = cmp[cmp['Algoritmo'] == 'GBT (atual)']['#'].values[0]
        st.info(f'🥇 **Vencedor:** {winner}\n\n📍 **GBT atual:** {gbt_rank}º lugar')

    with col_b:
        colors = ['#2ca02c' if a == 'GBT (atual)' else '#7f7f7f' for a in cmp['Algoritmo']]
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=cmp['MAE'], y=cmp['Algoritmo'],
            orientation='h', marker_color=colors,
            text=[f'{v:.4f}' for v in cmp['MAE']],
            textposition='outside',
        ))
        fig.update_layout(
            title='MAE por algoritmo (menor = melhor)',
            xaxis_title='MAE',
            yaxis={'categoryorder': 'total descending'},
            height=400,
        )
        st.plotly_chart(fig, use_container_width=True)

    st.markdown(
        '**Conclusões:**\n'
        '- **Ensemble vence single tree:** Decision Tree (≈0.99) é pior que GBT/RF\n'
        '- **Boosting vence Bagging:** GBT supera Random Forest\n'
        '- **XGBoost ganha por margem pequena** (~3.7%) mas requer lib externa\n'
        '- **GBT do Spark MLlib** é a escolha defensável para o paradigma da disciplina'
    )

# ------------------------------------------------------------
# TAB 2 — GBT vs Baselines
# ------------------------------------------------------------
with tab2:
    st.subheader('GBT (atual) vs baselines naive — 4 alvos')

    bl = load_baselines()
    bl_long = bl.melt(id_vars='target', var_name='Modelo', value_name='MAE')

    col_a, col_b = st.columns([1.2, 1])
    with col_a:
        st.dataframe(
            bl.set_index('target').style.format('{:.3f}').background_gradient(
                subset=['GBT'], cmap='RdYlGn_r'
            ),
            use_container_width=True,
        )

        # Ganho GBT vs melhor baseline por target
        st.markdown('**Ganho do GBT sobre melhor baseline:**')
        gains = []
        for _, row in bl.iterrows():
            best_naive = min(row['naive1'], row['naive2'], row['naive3'])
            gain_pct = (best_naive - row['GBT']) / best_naive * 100
            gains.append({'target': row['target'], 'gain_pct': gain_pct})
        gains_df = pd.DataFrame(gains)
        st.dataframe(
            gains_df.set_index('target').style.format({'gain_pct': '+{:.2f}%'}).background_gradient(
                subset=['gain_pct'], cmap='Greens'
            ),
            use_container_width=True,
        )

    with col_b:
        fig = px.bar(
            bl_long, x='target', y='MAE', color='Modelo', barmode='group',
            color_discrete_map={'GBT': '#2ca02c', 'naive1': '#7f7f7f', 'naive2': '#bdbdbd', 'naive3': '#969696'},
            title='MAE por target — GBT vs baselines',
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

    st.success('✅ GBT bate os 3 baselines em todos os 4 alvos, com ganho entre +8.8% e +13.6%.')

# ------------------------------------------------------------
# TAB 3 — Análise Segmentada
# ------------------------------------------------------------
with tab3:
    st.subheader('Onde o modelo erra mais?')

    col_a, col_b = st.columns(2)

    with col_a:
        st.markdown('**MAE por hora do dia (target_dep_t1)**')
        mae_hour = load_mae_by_hour()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=mae_hour['hour_of_day'], y=mae_hour['mae_dep'],
                                  mode='lines+markers', name='Departures', line={'color': '#2c7fb8'}))
        fig.add_trace(go.Scatter(x=mae_hour['hour_of_day'], y=mae_hour['mae_arr'],
                                  mode='lines+markers', name='Arrivals', line={'color': '#d95f0e'}))
        fig.update_layout(xaxis_title='Hora do dia', yaxis_title='MAE',
                          xaxis={'tickmode': 'linear', 'tick0': 0, 'dtick': 2},
                          height=400)
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        st.markdown('**MAE por popularity_tier**')
        mae_tier = load_mae_by_tier().sort_values('mae_dep', ascending=False)
        fig = go.Figure()
        fig.add_trace(go.Bar(x=mae_tier['popularity_tier'], y=mae_tier['mae_dep'],
                              name='Departures', marker_color='#2c7fb8'))
        fig.add_trace(go.Bar(x=mae_tier['popularity_tier'], y=mae_tier['mae_arr'],
                              name='Arrivals', marker_color='#d95f0e'))
        fig.update_layout(barmode='group', xaxis_title='Tier', yaxis_title='MAE', height=400)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown('---')

    st.markdown('**Top 20 estações com pior MAE** (mínimo 100 predições no val)')
    top = load_top_stations().head(20).copy()
    top['station_short'] = top['station_name'].str[:40]
    fig = go.Figure(go.Bar(
        x=top['mae_dep'], y=top['station_short'],
        orientation='h', marker_color='#d95f0e',
        text=[f' {v:.2f} (n={n})' for v, n in zip(top['mae_dep'], top['n'])],
        textposition='outside',
    ))
    fig.update_layout(yaxis={'categoryorder': 'total ascending'},
                       xaxis_title='MAE departures',
                       height=600)
    st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------------------
# TAB 4 — Threshold do Alerta
# ------------------------------------------------------------
with tab4:
    st.subheader('Calibração do threshold do alerta CRITICAL')
    st.markdown('Cada ponto = um candidato de threshold. Trade-off entre captar muito (recall alto) e não dar falso alarme (precision alto).')

    thr_df = load_threshold_grid()

    col_a, col_b = st.columns([1.4, 1])

    with col_a:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=thr_df['thr'], y=thr_df['P'],
                                  mode='lines+markers', name='Precision', line={'color': '#2c7fb8'}))
        fig.add_trace(go.Scatter(x=thr_df['thr'], y=thr_df['R'],
                                  mode='lines+markers', name='Recall', line={'color': '#d95f0e'}))
        fig.add_trace(go.Scatter(x=thr_df['thr'], y=thr_df['F1'],
                                  mode='lines+markers', name='F1', line={'color': '#2ca02c', 'width': 3}))
        # Marcar threshold ótimo
        best_idx = thr_df['F1'].idxmax()
        best_thr = thr_df.loc[best_idx, 'thr']
        fig.add_vline(x=best_thr, line_dash='dash', line_color='red',
                       annotation_text=f'F1 ótimo (thr={best_thr})')
        fig.update_layout(xaxis_title='Threshold (|net_flow| previsto)',
                           yaxis_title='Métrica', height=450)
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        # Slider pra escolher threshold
        st.markdown('**Escolha o threshold:**')
        thr_choice = st.select_slider(
            'Threshold (bikes / 30min)',
            options=thr_df['thr'].tolist(),
            value=best_thr,
        )
        row = thr_df[thr_df['thr'] == thr_choice].iloc[0]

        st.metric('Precision', f'{row["P"]:.3f}')
        st.metric('Recall',    f'{row["R"]:.3f}')
        st.metric('F1',        f'{row["F1"]:.3f}')

        st.markdown(f'**TP:** {int(row["TP"])} · **FP:** {int(row["FP"])} · **FN:** {int(row["FN"])} · **TN:** {int(row["TN"])}')

    # Confusion matrix do threshold escolhido
    st.markdown('---')
    st.markdown(f'**Confusion matrix (threshold = {thr_choice})**')

    import numpy as np
    cm = np.array([[int(row['TN']), int(row['FP'])],
                   [int(row['FN']), int(row['TP'])]])
    fig = px.imshow(
        cm, text_auto=',d',
        x=['Pred OK', 'Pred CRITICAL'],
        y=['Obs OK', 'Obs CRITICAL'],
        color_continuous_scale='Blues',
        aspect='auto',
    )
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

    st.info(
        f'Em uma frase: com threshold de **{thr_choice}**, o modelo dispara '
        f'**{int(row["TP"] + row["FP"]):,} alertas** no val, dos quais '
        f'**{int(row["TP"])} são corretos** ({row["P"]*100:.1f}% precision) e '
        f'**{int(row["FN"])} eventos reais passam batido** ({(1-row["R"])*100:.1f}% perdidos).'
    )

# ------------------------------------------------------------
# TAB 5 — Predicted vs Observed
# ------------------------------------------------------------
with tab5:
    st.subheader('Quão próximo a previsão fica do observado?')

    scatter = load_scatter()

    col_a, col_b = st.columns(2)

    for ax, col, label, color in [
        (col_a, 'departures', 'Departures (saídas)', '#2c7fb8'),
        (col_b, 'arrivals', 'Arrivals (chegadas)', '#d95f0e'),
    ]:
        pred_col = f'predicted_{col}'
        obs_col  = f'observed_{col}'
        with ax:
            lim = max(scatter[pred_col].max(), scatter[obs_col].max())
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=scatter[obs_col], y=scatter[pred_col],
                mode='markers',
                marker={'size': 5, 'color': color, 'opacity': 0.4},
                name='Predições',
            ))
            fig.add_trace(go.Scatter(
                x=[0, lim], y=[0, lim],
                mode='lines', line={'dash': 'dash', 'color': 'gray'},
                name='y = x (perfeito)',
            ))
            fig.update_layout(
                title=label,
                xaxis_title=f'Observed {col}',
                yaxis_title=f'Predicted {col}',
                height=450,
            )
            st.plotly_chart(fig, use_container_width=True)

    st.markdown('Quanto mais próximo da linha diagonal, melhor a previsão.')

# ------------------------------------------------------------
# TAB 6 — Explorador
# ------------------------------------------------------------
with tab6:
    st.subheader('Explorador de predições')
    st.markdown('Filtre por estação e veja as predições.')

    sample = load_predictions_sample()
    stations = sorted(sample['station_name'].dropna().unique())

    col_filter, col_summary = st.columns([1, 2])

    with col_filter:
        chosen = st.selectbox('Estação:', stations[:200])  # limita pra não pesar combo

        alert_filter = st.radio('Filtrar por alerta:', ['Todos', 'CRITICAL apenas', 'OK apenas'])

    # Filtro
    df = sample[sample['station_name'] == chosen].copy()
    if alert_filter == 'CRITICAL apenas':
        df = df[df['predicted_alert'] == 'CRITICAL']
    elif alert_filter == 'OK apenas':
        df = df[df['predicted_alert'] == 'OK']
    df = df.sort_values('window_30min')

    with col_summary:
        st.markdown(f'**{chosen}**')
        n_total = len(df)
        n_crit = (df['predicted_alert'] == 'CRITICAL').sum()
        st.markdown(f'- Predições no val: **{n_total}**')
        st.markdown(f'- CRITICAL: **{n_crit}** ({n_crit/n_total*100:.1f}% se n>0)' if n_total > 0 else '- (sem predições)')
        st.markdown(f'- Confidence média: **{df["prediction_confidence"].mean():.3f}**' if n_total > 0 else '')

    if n_total > 0:
        st.dataframe(
            df[['window_30min', 'hour_of_day', 'day_of_week', 'predicted_departures',
                'predicted_arrivals', 'predicted_net_flow', 'predicted_alert',
                'prediction_confidence']]
            .head(50)
            .style.format({
                'predicted_departures': '{:.2f}',
                'predicted_arrivals': '{:.2f}',
                'predicted_net_flow': '{:+.2f}',
                'prediction_confidence': '{:.3f}',
            }),
            use_container_width=True,
        )

        # Time series chart
        st.markdown('**Série temporal de predicted_net_flow**')
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=df['window_30min'], y=df['predicted_net_flow'],
            mode='lines+markers',
            line={'color': '#2c7fb8'},
            marker={
                'color': df['predicted_alert'].map({'CRITICAL': '#d62728', 'OK': '#2c7fb8'}),
                'size': df['predicted_alert'].map({'CRITICAL': 10, 'OK': 4}),
            },
        ))
        fig.add_hline(y=3, line_dash='dash', line_color='red', annotation_text='Threshold CRITICAL (+3)')
        fig.add_hline(y=-3, line_dash='dash', line_color='red')
        fig.update_layout(xaxis_title='Janela de tempo', yaxis_title='Predicted net flow', height=400)
        st.plotly_chart(fig, use_container_width=True)

st.markdown('---')
st.caption(f'Modelo: `{kpis["model_version"]}` · Pipeline: Spark MLlib GBT · Dados: Gold layer Delta')
