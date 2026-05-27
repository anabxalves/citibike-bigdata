"""Pré-calcula agregados usados pelo dashboard Streamlit.
Salva em dados/gold/dashboard/ (parquet + json).
Roda 1 vez; dashboard depois lê só esses arquivos.
"""
import sys, os, json
from pathlib import Path
os.environ['PYSPARK_PYTHON'] = sys.executable

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from delta import configure_spark_with_delta_pip

GOLD = Path('/home/jovyan/work/dados/gold')
OUT  = GOLD / 'dashboard'
OUT.mkdir(parents=True, exist_ok=True)

spark = configure_spark_with_delta_pip(
    SparkSession.builder.appName('dashboard_prep')
    .config('spark.driver.memory', '3g')
    .config('spark.sql.shuffle.partitions', '32')
    .config('spark.sql.session.timeZone', 'America/New_York')
    .config('spark.sql.extensions', 'io.delta.sql.DeltaSparkSessionExtension')
    .config('spark.sql.catalog.spark_catalog', 'org.apache.spark.sql.delta.catalog.DeltaCatalog')
    .master('local[2]')
).getOrCreate()
spark.sparkContext.setLogLevel('ERROR')

predictions  = spark.read.format('delta').load(str(GOLD / 'predictions'))
demand_30    = spark.read.format('delta').load(str(GOLD / 'demand_30min'))
dim_stations = spark.read.format('delta').load(str(GOLD / 'dim_stations'))

# Reconstrói eval_df (predictions JOIN demand_30 pra ter observed)
target_window_expr = F.col('window_30min') + F.expr('INTERVAL 30 MINUTES') * F.col('horizon')
predictions_w = predictions.withColumn('target_window', target_window_expr)

observed = demand_30.select(
    F.col('station_id').alias('o_station'),
    F.col('window_30min').alias('o_window'),
    F.col('departures').cast('double').alias('observed_departures'),
    F.col('arrivals').cast('double').alias('observed_arrivals'),
)
eval_df = predictions_w.join(
    observed,
    (predictions_w.station_id == observed.o_station) &
    (predictions_w.target_window == observed.o_window),
    'left'
).drop('o_station', 'o_window').filter(F.col('observed_departures').isNotNull())

eval_df = (
    eval_df
    .withColumn('observed_net_flow', F.col('observed_arrivals') - F.col('observed_departures'))
    .withColumn('err_dep', F.col('predicted_departures') - F.col('observed_departures'))
    .withColumn('err_arr', F.col('predicted_arrivals')   - F.col('observed_arrivals'))
    .withColumn('abs_err_dep', F.abs(F.col('err_dep')))
    .withColumn('abs_err_arr', F.abs(F.col('err_arr')))
).cache()

# ============================================================
# 1. KPIs globais
# ============================================================
print('Calculando KPIs...')
n_total = predictions.count()
n_critical = predictions.filter(F.col('predicted_alert') == 'CRITICAL').count()
n_stations = predictions.select('station_id').distinct().count()
n_h1 = predictions.filter(F.col('horizon') == 1).count()

mae_h1_dep = eval_df.filter(F.col('horizon') == 1).agg(F.avg('abs_err_dep')).collect()[0][0]
mae_h2_dep = eval_df.filter(F.col('horizon') == 2).agg(F.avg('abs_err_dep')).collect()[0][0]

# Distribuição confidence
conf_stats = predictions.agg(
    F.min('prediction_confidence').alias('min'),
    F.expr('percentile(prediction_confidence, 0.5)').alias('p50'),
    F.avg('prediction_confidence').alias('mean'),
    F.expr('percentile(prediction_confidence, 0.95)').alias('p95'),
    F.max('prediction_confidence').alias('max'),
).collect()[0]

kpis = {
    'n_total': n_total,
    'n_critical': n_critical,
    'pct_critical': round(n_critical / n_total * 100, 2),
    'n_stations': n_stations,
    'mae_h1_dep': round(mae_h1_dep, 4),
    'mae_h2_dep': round(mae_h2_dep, 4),
    'conf_min': round(conf_stats['min'], 3),
    'conf_p50': round(conf_stats['p50'], 3),
    'conf_mean': round(conf_stats['mean'], 3),
    'conf_p95': round(conf_stats['p95'], 3),
    'conf_max': round(conf_stats['max'], 3),
    'model_version': predictions.select('model_version').first()[0],
    'window_min': str(predictions.agg(F.min('window_30min')).collect()[0][0]),
    'window_max': str(predictions.agg(F.max('window_30min')).collect()[0][0]),
}
with open(OUT / 'kpis.json', 'w') as f:
    json.dump(kpis, f, indent=2)
print(f'  KPIs salvos: {kpis}')

# ============================================================
# 2. MAE por hora do dia (target_dep_t1)
# ============================================================
print('MAE por hora...')
mae_hour = (
    eval_df.filter(F.col('horizon') == 1)
    .groupBy('hour_of_day')
    .agg(
        F.avg('abs_err_dep').alias('mae_dep'),
        F.avg('abs_err_arr').alias('mae_arr'),
        F.count('*').alias('n'),
    )
    .orderBy('hour_of_day')
    .toPandas()
)
mae_hour.to_parquet(OUT / 'mae_by_hour.parquet', index=False)
print(f'  {len(mae_hour)} linhas')

# ============================================================
# 3. MAE por popularity_tier (target_dep_t1)
# ============================================================
print('MAE por tier...')
eval_w_tier = eval_df.join(
    dim_stations.select(F.col('station_id').alias('ds_id'), 'popularity_tier'),
    eval_df.station_id == F.col('ds_id'),
    'left',
).drop('ds_id').fillna({'popularity_tier': 'unknown'})

mae_tier = (
    eval_w_tier.filter(F.col('horizon') == 1)
    .groupBy('popularity_tier')
    .agg(
        F.avg('abs_err_dep').alias('mae_dep'),
        F.avg('abs_err_arr').alias('mae_arr'),
        F.count('*').alias('n'),
    )
    .toPandas()
)
mae_tier.to_parquet(OUT / 'mae_by_tier.parquet', index=False)
print(f'  {len(mae_tier)} linhas')

# ============================================================
# 4. Top 30 piores estações
# ============================================================
print('Top piores estações...')
top_stations = (
    eval_df.filter(F.col('horizon') == 1)
    .groupBy('station_id', 'station_name')
    .agg(F.avg('abs_err_dep').alias('mae_dep'), F.count('*').alias('n'))
    .filter(F.col('n') >= 100)
    .orderBy(F.desc('mae_dep'))
    .limit(30)
    .toPandas()
)
top_stations.to_parquet(OUT / 'top_worst_stations.parquet', index=False)
print(f'  {len(top_stations)} linhas')

# ============================================================
# 5. Amostra de predictions pra explorador (10k pontos)
# ============================================================
print('Sample predictions...')
sample_pred = (
    predictions.filter(F.col('horizon') == 1)
    .sample(0.05, seed=42)
    .limit(10000)
    .select('station_id', 'station_name', 'window_30min', 'hour_of_day',
            'day_of_week', 'predicted_departures', 'predicted_arrivals',
            'predicted_net_flow', 'predicted_alert', 'prediction_confidence')
    .toPandas()
)
sample_pred.to_parquet(OUT / 'sample_predictions.parquet', index=False)
print(f'  {len(sample_pred)} linhas')

# ============================================================
# 6. Confidence distribution (5000 pontos)
# ============================================================
print('Confidence...')
conf_sample = (
    predictions
    .select('prediction_confidence', 'horizon', 'predicted_alert')
    .sample(0.02, seed=42)
    .limit(8000)
    .toPandas()
)
conf_sample.to_parquet(OUT / 'confidence_sample.parquet', index=False)
print(f'  {len(conf_sample)} linhas')

# ============================================================
# 7. Predicted vs Observed scatter (5000 pontos)
# ============================================================
print('Scatter predicted vs observed...')
scatter = (
    eval_df.filter(F.col('horizon') == 1)
    .select('predicted_departures', 'observed_departures',
            'predicted_arrivals', 'observed_arrivals')
    .sample(0.02, seed=42)
    .limit(5000)
    .toPandas()
)
scatter.to_parquet(OUT / 'scatter_pred_vs_obs.parquet', index=False)
print(f'  {len(scatter)} linhas')

# ============================================================
# 8. Comparação de algoritmos (json já existe)
# ============================================================
import shutil
src = GOLD / '_comparison_results.json'
if src.exists():
    shutil.copy(src, OUT / 'comparison_results.json')
    print(f'  comparação copiada')

# ============================================================
# 9. Threshold grid (já calculada no Notebook 06, hardcoded)
# ============================================================
threshold_grid = [
    {'thr': 3.00, 'TP': 1507, 'FP': 2629, 'FN': 4067, 'TN': 212155, 'P': 0.364, 'R': 0.270, 'F1': 0.310},
    {'thr': 3.60, 'TP': 1252, 'FP': 1695, 'FN': 4322, 'TN': 213089, 'P': 0.425, 'R': 0.225, 'F1': 0.294},
    {'thr': 4.20, 'TP': 1044, 'FP': 1160, 'FN': 4530, 'TN': 213624, 'P': 0.474, 'R': 0.187, 'F1': 0.268},
    {'thr': 4.80, 'TP':  867, 'FP':  794, 'FN': 4707, 'TN': 213990, 'P': 0.522, 'R': 0.156, 'F1': 0.240},
    {'thr': 5.40, 'TP':  708, 'FP':  533, 'FN': 4866, 'TN': 214251, 'P': 0.571, 'R': 0.127, 'F1': 0.208},
    {'thr': 6.00, 'TP':  544, 'FP':  357, 'FN': 5030, 'TN': 214427, 'P': 0.604, 'R': 0.098, 'F1': 0.168},
    {'thr': 6.60, 'TP':  400, 'FP':  229, 'FN': 5174, 'TN': 214555, 'P': 0.636, 'R': 0.072, 'F1': 0.129},
    {'thr': 7.20, 'TP':  302, 'FP':  141, 'FN': 5272, 'TN': 214643, 'P': 0.682, 'R': 0.054, 'F1': 0.100},
    {'thr': 7.80, 'TP':  225, 'FP':   90, 'FN': 5349, 'TN': 214694, 'P': 0.714, 'R': 0.040, 'F1': 0.076},
    {'thr': 9.00, 'TP':  124, 'FP':   43, 'FN': 5450, 'TN': 214741, 'P': 0.743, 'R': 0.022, 'F1': 0.043},
    {'thr':12.00, 'TP':   40, 'FP':    7, 'FN': 5534, 'TN': 214777, 'P': 0.851, 'R': 0.007, 'F1': 0.014},
]
with open(OUT / 'threshold_grid.json', 'w') as f:
    json.dump(threshold_grid, f, indent=2)
print('  threshold_grid salvo')

# ============================================================
# 10. Baselines MAE (do Notebook 06)
# ============================================================
baselines_mae = [
    {'target': 'dep_t1', 'GBT': 0.894, 'naive1': 1.960, 'naive2': 0.985, 'naive3': 1.059},
    {'target': 'dep_t2', 'GBT': 0.937, 'naive1': 1.958, 'naive2': 1.057, 'naive3': 1.136},
    {'target': 'arr_t1', 'GBT': 1.044, 'naive1': 1.414, 'naive2': 1.173, 'naive3': 1.270},
    {'target': 'arr_t2', 'GBT': 1.093, 'naive1': 1.412, 'naive2': 1.267, 'naive3': 1.359},
]
with open(OUT / 'baselines_mae.json', 'w') as f:
    json.dump(baselines_mae, f, indent=2)

spark.stop()
print(f'\nTodos os artefatos em {OUT}')
