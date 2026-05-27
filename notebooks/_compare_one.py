"""Treina UM algoritmo isolado e salva resultado em JSON.
Cada execução abre uma SparkSession nova → JVM limpa.
Uso: python _compare_one.py <linear|dt|rf|gbt|xgboost>
"""
import sys, os, time, json
from pathlib import Path

if len(sys.argv) != 2:
    print('Uso: python _compare_one.py <linear|dt|rf|gbt|xgboost>')
    sys.exit(1)

MODEL_NAME = sys.argv[1].lower()
TARGET = 'target_dep_t1'
TRAIN_DATE_END = '2026-01-20'
VAL_DATE_END   = '2026-02-01'
LAG_FEATURES = [1, 2, 4]
RESULTS_FILE = '/home/jovyan/work/dados/gold/_comparison_results.json'

os.environ['PYSPARK_PYTHON'] = sys.executable
from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F
from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler, StringIndexer, OneHotEncoder
from pyspark.ml.regression import (
    LinearRegression, DecisionTreeRegressor, RandomForestRegressor, GBTRegressor
)
from pyspark.ml.evaluation import RegressionEvaluator
from delta import configure_spark_with_delta_pip

spark = configure_spark_with_delta_pip(
    SparkSession.builder
    .appName(f'CitiBike_Compare_{MODEL_NAME}')
    .config('spark.driver.memory', '3500m')
    .config('spark.sql.shuffle.partitions', '32')
    .config('spark.sql.session.timeZone', 'America/New_York')
    .config('spark.sql.extensions', 'io.delta.sql.DeltaSparkSessionExtension')
    .config('spark.sql.catalog.spark_catalog', 'org.apache.spark.sql.delta.catalog.DeltaCatalog')
    .master('local[*]')
).getOrCreate()
spark.sparkContext.setLogLevel('ERROR')

GOLD = Path('/home/jovyan/work/dados/gold')
demand_30 = spark.read.format('delta').load(str(GOLD / 'demand_30min'))
dim_stations = spark.read.format('delta').load(str(GOLD / 'dim_stations'))
station_profile = spark.read.format('delta').load(str(GOLD / 'station_hourly_profile'))
agg_hourly = spark.read.format('delta').load(str(GOLD / 'agg_demand_hourly'))

w_station = Window.partitionBy('station_id').orderBy('window_30min')
df_fe = demand_30.select(
    'station_id', 'station_name', 'window_30min', 'hour_of_day', 'day_of_week',
    'is_peak_hour', 'departures', 'arrivals',
)
for lag in LAG_FEATURES:
    df_fe = (
        df_fe
        .withColumn(f'dep_lag{lag}', F.lag('departures', lag).over(w_station))
        .withColumn(f'arr_lag{lag}', F.lag('arrivals', lag).over(w_station))
    )
df_fe = (
    df_fe
    .withColumn('dep_rolling_avg_4', F.avg('departures').over(w_station.rowsBetween(-4, -1)))
    .withColumn('arr_rolling_avg_4', F.avg('arrivals').over(w_station.rowsBetween(-4, -1)))
    .withColumn('is_weekend', F.col('day_of_week').isin([1, 7]).cast('int'))
    .withColumn(TARGET, F.lead('departures', 1).over(w_station))
)

# Joins
dim_slim = dim_stations.select(F.col('station_id').alias('d_station'), 'popularity_tier')
df_fe = df_fe.join(dim_slim, df_fe.station_id == F.col('d_station'), 'left').drop('d_station')

profile_slim = station_profile.select(
    F.col('start_station_id').alias('p_station_id'),
    F.col('hour_of_day').alias('p_hour'),
    F.col('day_of_week').alias('p_dow'),
    F.col('avg_trips_per_day').alias('hist_avg_trips_per_day'),
    F.col('total_trips').alias('hist_total_trips'),
)
df_fe = df_fe.join(
    profile_slim,
    (df_fe.station_id == profile_slim.p_station_id) &
    (df_fe.hour_of_day == profile_slim.p_hour) &
    (df_fe.day_of_week == profile_slim.p_dow),
    'left'
).drop('p_station_id', 'p_hour', 'p_dow')

weather_holiday = agg_hourly.select(
    F.col('station_id').alias('w_station_id'),
    F.col('date').alias('w_date'),
    F.col('hour_of_day').alias('w_hour'),
    F.col('is_holiday').cast('int').alias('is_holiday'),
    F.col('weather_temp_c'), F.col('weather_precip_mm'),
    F.col('weather_is_raining').cast('int').alias('weather_is_raining'),
    F.col('weather_category'),
)
df_fe = df_fe.withColumn('window_date', F.to_date('window_30min'))
df_fe = df_fe.join(
    weather_holiday,
    (df_fe.station_id == weather_holiday.w_station_id) &
    (df_fe.window_date == weather_holiday.w_date) &
    (df_fe.hour_of_day == weather_holiday.w_hour),
    'left'
).drop('w_station_id', 'w_date', 'w_hour', 'window_date')

features_required = [f'dep_lag{l}' for l in LAG_FEATURES] + [f'arr_lag{l}' for l in LAG_FEATURES]
features_required += ['dep_rolling_avg_4', 'arr_rolling_avg_4']
df_fe = df_fe.dropna(subset=features_required + [TARGET])
df_fe = df_fe.fillna({
    'popularity_tier': 'unknown', 'hist_avg_trips_per_day': 0.0, 'hist_total_trips': 0,
    'is_holiday': 0, 'weather_temp_c': 0.0, 'weather_precip_mm': 0.0,
    'weather_is_raining': 0, 'weather_category': 'unknown',
})

train_df = df_fe.filter(F.col('window_30min') < F.lit(TRAIN_DATE_END).cast('timestamp'))
val_df   = df_fe.filter(
    (F.col('window_30min') >= F.lit(TRAIN_DATE_END).cast('timestamp')) &
    (F.col('window_30min') <  F.lit(VAL_DATE_END).cast('timestamp'))
)

idx_pop = StringIndexer(inputCol='popularity_tier', outputCol='popularity_idx', handleInvalid='keep')
ohe_pop = OneHotEncoder(inputCol='popularity_idx', outputCol='popularity_oh', handleInvalid='keep')
idx_w = StringIndexer(inputCol='weather_category', outputCol='weather_idx', handleInvalid='keep')
ohe_w = OneHotEncoder(inputCol='weather_idx', outputCol='weather_oh', handleInvalid='keep')

feature_cols = [
    'hour_of_day', 'day_of_week', 'is_weekend', 'is_peak_hour',
    'departures', 'arrivals',
    'hist_avg_trips_per_day', 'hist_total_trips',
    'dep_rolling_avg_4', 'arr_rolling_avg_4',
    'is_holiday', 'weather_temp_c', 'weather_precip_mm', 'weather_is_raining',
]
feature_cols += [f'dep_lag{l}' for l in LAG_FEATURES]
feature_cols += [f'arr_lag{l}' for l in LAG_FEATURES]

assembler = VectorAssembler(
    inputCols=feature_cols + ['popularity_oh', 'weather_oh'],
    outputCol='features', handleInvalid='keep',
)

PREP = [idx_pop, ohe_pop, idx_w, ohe_w, assembler]

# Define o estimator de acordo com o modelo solicitado
if MODEL_NAME == 'linear':
    est = LinearRegression(featuresCol='features', labelCol=TARGET)
    display_name = 'Linear Regression'
elif MODEL_NAME == 'dt':
    est = DecisionTreeRegressor(featuresCol='features', labelCol=TARGET, maxDepth=5, seed=42)
    display_name = 'Decision Tree'
elif MODEL_NAME == 'rf':
    est = RandomForestRegressor(featuresCol='features', labelCol=TARGET, numTrees=30, maxDepth=5, seed=42)
    display_name = 'Random Forest'
elif MODEL_NAME == 'gbt':
    est = GBTRegressor(featuresCol='features', labelCol=TARGET, maxDepth=5, maxIter=50, seed=42)
    display_name = 'GBT (atual)'
elif MODEL_NAME == 'xgboost':
    from xgboost.spark import SparkXGBRegressor
    est = SparkXGBRegressor(
        features_col='features', label_col=TARGET,
        max_depth=5, n_estimators=50, random_state=42, num_workers=1,
    )
    display_name = 'XGBoost'
else:
    print(f'Modelo desconhecido: {MODEL_NAME}')
    sys.exit(1)

pipeline = Pipeline(stages=PREP + [est])
print(f'\n>> Treinando {display_name}...', flush=True)
t0 = time.time()
model = pipeline.fit(train_df)
train_time = time.time() - t0

preds = model.transform(val_df)
mae  = RegressionEvaluator(labelCol=TARGET, predictionCol='prediction', metricName='mae' ).evaluate(preds)
rmse = RegressionEvaluator(labelCol=TARGET, predictionCol='prediction', metricName='rmse').evaluate(preds)
r2   = RegressionEvaluator(labelCol=TARGET, predictionCol='prediction', metricName='r2'  ).evaluate(preds)

result = {
    'algorithm': display_name,
    'mae': mae, 'rmse': rmse, 'r2': r2,
    'train_time_s': train_time,
}
print(f'   {display_name}: MAE={mae:.4f}  RMSE={rmse:.4f}  R2={r2:.4f}  ({train_time:.1f}s)')

# Append no JSON
if os.path.exists(RESULTS_FILE):
    with open(RESULTS_FILE) as f:
        results = json.load(f)
else:
    results = []
# Remover entrada anterior do mesmo algoritmo, se houver
results = [r for r in results if r['algorithm'] != display_name]
results.append(result)
with open(RESULTS_FILE, 'w') as f:
    json.dump(results, f, indent=2)
print(f'Resultado salvo em {RESULTS_FILE}')

spark.stop()
