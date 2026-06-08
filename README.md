# Citi Bike NY: Inteligência e Otimização Logística

> Projeto desenvolvido para a disciplina de Fundamentos de Big Data na graduação em Ciência da Computação na CESAR School

## Equipe
<table align="center">
	<tr>
		<td align="center">
			<a href="https://github.com/anabxalves">
				<img src="https://avatars.githubusercontent.com/u/108446826?v=4" width="200px;" alt="Foto Ana"/><br>
				<sub>
					<b>Ana Alves</b>
				</sub>
			</a>
		</td>
		<td align="center">
			<a href="https://github.com/Caiobadv">
				<img src="https://avatars.githubusercontent.com/u/117755420?v=4" width="200px;" alt="Foto Caio"/><br>
				<sub>
					<b>Caio Barreto</b>
				</sub>
			</a>
		</td>
		<td align="center">
			<a href="https://github.com/Arrudadiego">
				<img src="https://avatars.githubusercontent.com/u/116604134?v=4" width="200px;" alt="Foto Diego"/><br>
				<sub>
					<b>Diego Arruda</b>
				</sub>
			</a>
		</td>
		<td align="center">
			<a href="https://github.com/hhenrique7510">
				<img src="https://avatars.githubusercontent.com/u/112914701?v=4" width="200px;" alt="Foto Henrique"/><br>
				<sub>
					<b>Henrique Roma</b>
				</sub>
			</a>
		</td>
	</tr>
	<tr>
		<td align="center">
			<a href="https://github.com/joaohlafeta">
				<img src="https://avatars.githubusercontent.com/u/105346791?v=4" width="200px;" alt="Foto João"/><br>
				<sub>
					<b>João Lafetá</b>
				</sub>
			</a>
		</td>
		<td align="center">
			<a href="https://github.com/Cenafowzin">
				<img src="https://avatars.githubusercontent.com/u/83378430?v=4" width="200px;" alt="Foto Rodrigo"/><br>
				<sub>
					<b>Rodrigo Dubeux</b>
				</sub>
			</a>
		</td>
		<td align="center">
			<a href="https://github.com/VictorHTenorio">
				<img src="https://avatars.githubusercontent.com/u/101901740?v=4" width="200px;" alt="Foto Victor"/><br>
				<sub>
					<b>Victor Hora</b>
				</sub>
			</a>
		</td>
	</tr>
</table>

## Entregas

### 1. AV1

[Acesse aqui](./documentacao/av1) os materiais da entrega:
- [Diagrama de Arquitetura](./documentacao/av1/diagrama-arquitetura.png), descrevendo as tecnologias já utilizadas e quais poderiam ser usadas para refinamento (tecnologias pagas) e justificativa da escolha;
- [PDF](./documentacao/av1/av1-relatorio.pdf) e [README](./documentacao/av1/readme.md) descrevendo o atual estado de implementação da arquitetura, divisão de tarefas dentro da equipe e o checklist com o estado atual de cada parte do pipeline;
- [Slides](./documentacao/av1/av1-apresentacao.pdf) da apresentação em sala.

### 2. AV2

Na primeira entrega, o projeto estava concentrado na fundação de Engenharia de Dados: ingestão batch, simulação de eventos, transformação Bronze/Silver/Gold e preparação das tabelas analíticas. Em outras palavras, o repositório provava que era possível extrair, limpar, enriquecer e organizar os dados em uma arquitetura Medallion executável localmente com PySpark e Delta Lake.

O estado atual do repositório avança para a aplicação prática do conteúdo trabalhado na disciplina: usar a camada Gold para experimentar modelos preditivos, entender como eles interagem com um ambiente Big Data e demonstrar como suas saídas podem alimentar análises de negócio. Foram adicionadas três frentes principais:

- **Modelo preditivo de demanda:** notebook `06_predictive_model.ipynb`, responsável por treinar modelos Spark MLlib para prever partidas e chegadas por estação em janelas futuras de 30 minutos e 1 hora.
- **Motor de ROI:** notebook `07_roi_engine.ipynb`, responsável por traduzir os alertas do modelo em métricas financeiras e operacionais.
- **Dashboard de negócio:** app `dashboard_roi.py` em Streamlit, responsável por expor KPIs de ruptura, custo de rebalanceamento, receita recuperada, rotatividade de ativos e ranking de estações com maior impacto financeiro.

Essa evolução muda o papel da camada Gold: ela deixa de ser apenas o fim técnico do ETL e passa a ser a base de consumo para experimentação com modelos, análises e tomada de decisão.

## Contexto

Operando como um pilar essencial do transporte público em uma metrópole de alta densidade, o Citi Bike NY possui um sistema que gere um volume massivo de dados estruturados e semiestruturados, proveniente de milhões de viagens e integrações externas. Porém, a gestão dessa frota enfrenta desafios constantes de equilíbrio de inventário em tempo real, evidenciada pela lacuna na capacidade de antecipação logística, representado pela ruptura de estoque (estações que ficam sem bicicletas disponíveis em horários de pico) e superlotação (estações em polos comerciais que atingem a capacidade máxima, impedindo que usuários finalizem suas viagens).

Além disso, os custos reativos associados a essas variações, como, por exemplo, o rebalanceamento da frota (movimentação de bicicletas via caminhões) são frequentemente empregados de forma reativa, gerando gastos operacionais elevados e ineficientes.

Dessa forma, este projeto foca no desenvolvimento de uma solução de Big Data voltada para a mobilidade urbana, especificamente no sistema de compartilhamento de bicicletas de Nova York, o Citi Bike.

## Solução

Propomos a implementação de um pipeline de Big Data que integra dados históricos de viagens com variáveis climáticas horárias e calendários de feriados. Através de um fluxo que abrange desde a ingestão até a transformação avançada em ambiente distribuído, o projeto demonstra como dado bruto pode ser preparado para inteligência operacional e análise de negócio.

Utilizando da inteligência aplicada e potencializada pelo Big Data, a solução experimenta modelos preditivos para antecipar a demanda de passageiros por estação e janela de tempo, conectando a previsão técnica a cenários de redução de custo logístico e maximização de receita operacional por estação.

No estado atual, o pipeline cobre o ciclo completo de aprendizado aplicado:

1. **Dados brutos:** viagens Citi Bike, estações, clima e feriados são ingeridos na camada Bronze.
2. **Dados confiáveis:** a camada Silver padroniza schemas, remove duplicidades, calcula distâncias, enriquece com clima/feriados e salva os dados em Delta Lake.
3. **Dados analíticos:** a camada Gold cria dimensões, fatos, agregações horárias e janelas de demanda de 15 e 30 minutos.
4. **Experimentação preditiva:** o modelo usa a Gold para estimar fluxos futuros de partidas e chegadas.
5. **Aplicação de negócio:** o motor de ROI transforma alertas logísticos em custo evitado, receita recuperada e priorização de estações.
6. **Consumo pelo usuário:** o dashboard Streamlit apresenta os KPIs e rankings para análise executiva e operacional.

## Estrutura do Repositório
O projeto foi estruturado visando a clareza e a separação de responsabilidades, assim como o cumprimento dos requisitos de organização e boas práticas. Abaixo está a árvore principal do projeto e o que cada diretório faz:

```text
citibike-bigdata/
├── dados/                  # Inicialmente vazia - é preenchida com a execução dos Notebooks
│   ├── bronze/
│   ├── silver/
│   └── gold/
├── documentacao/           # Artefatos visuais e relatórios técnicos
├── notebooks/              # ETL, modelagem, ROI e dashboard
│   ├── 01_batch_ingestion.ipynb
│   ├── 02_event_stream_simulator_linux.ipynb
│   ├── 03_silver_layer.ipynb
│   ├── 04_gold_layer.ipynb
│   ├── 05_pyspark_pipeline.ipynb
│   ├── 06_predictive_model.ipynb
│   ├── 07_roi_engine.ipynb
│   └── dashboard_roi.py
├── docker-compose.yml      # Orquestração dos containers
└── Dockerfile              # Receita da imagem do Jupyter/Spark
```

### Detalhamento dos Diretórios e Arquivos
- `/dados`: É o nosso Data Lake local. Esta pasta vem vazia ao clonar o repositório. Ela é preenchida automaticamente e em tempo de execução pelos notebooks, seguindo a Arquitetura Medallion:
	- `bronze/`: Recebe os dados em seu formato mais puro e inalterado.
	- `silver/`: Contém os dados limpos, deduplicados, tipados e enriquecidos.
	- `gold/`: Armazena as tabelas agregadas e prontas para consumo de Business Intelligence e análises finais.

- `/notebooks`: O coração da operação nesta etapa do projeto. Contém o passo a passo iterativo para extrair, transformar, carregar, modelar e consumir os dados. Os notebooks estão numerados de 01 a 07 para garantir que o fluxo de execução siga a sequência lógica correta:
	- `01_batch_ingestion.ipynb`: ingestão batch dos dados históricos, clima, estações e feriados.
	- `02_event_stream_simulator_linux.ipynb`: simulação de eventos em micro-lotes para representar uma frente de streaming.
	- `03_silver_layer.ipynb`: limpeza, deduplicação, tipagem, enriquecimento e escrita em Delta Lake.
	- `04_gold_layer.ipynb`: criação do modelo analítico com dimensões, fatos e agregações.
	- `05_pyspark_pipeline.ipynb`: geração de janelas de demanda de 15 e 30 minutos, médias móveis, perfis históricos e alertas.
	- `06_predictive_model.ipynb`: treinamento e avaliação dos modelos de previsão de demanda.
	- `07_roi_engine.ipynb`: cálculo de KPIs financeiros e operacionais a partir das previsões.
	- `dashboard_roi.py`: dashboard Streamlit para consumo dos resultados de ROI.

- `/documentacao`: Guarda os entregáveis técnicos, diagramas de arquitetura e o relatório descritivo das decisões do projeto.

## Estado Final

### 1. Fundação de Dados

A base de Engenharia de Dados implementada na AV1 foi mantida e expandida. O pipeline local segue a Arquitetura Medallion:

- **Bronze:** dados em formato bruto, preservando a origem.
- **Silver:** dados tratados, normalizados, enriquecidos e persistidos com Delta Lake.
- **Gold:** dados prontos para consumo analítico, modelos e dashboard.

Na Gold, o projeto já possui tabelas como `fact_trips`, `dim_time`, `dim_stations`, `agg_demand_hourly`, `agg_station_balance`, `agg_weather_impact`, `demand_15min`, `demand_30min`, `demand_rolling_avg`, `station_hourly_profile` e `predictions`.

### 2. Frente de Modelos e Inteligência Aplicada

O notebook `06_predictive_model.ipynb` é a principal evolução da frente de inteligência. Ele parte das janelas de demanda da camada Gold e treina modelos para prever fluxos futuros por estação.

Principais decisões técnicas:

- A granularidade principal do modelo é de **30 minutos**, escolhida por apresentar melhor estabilidade no conjunto de desenvolvimento.
- Os horizontes de previsão são **t+1** e **t+2**, equivalentes a 30 minutos e 1 hora à frente.
- A formulação adotada é de **regressão multi-alvo**, prevendo partidas e chegadas futuras, em vez de uma classificação direta de evento crítico.
- O modelo principal usa **Spark MLlib GBTRegressor**, mantendo aderência ao paradigma distribuído do projeto.
- São criadas features temporais, lags, médias móveis, perfil histórico por estação e variáveis de contexto.
- Os artefatos do modelo são persistidos em `dados/models/`.
- As previsões são escritas na camada Gold em `dados/gold/predictions`.

Essa frente aproxima o projeto de uma aplicação prática de inteligência em Big Data: o pipeline deixa de apenas explicar o passado e passa a gerar sinais antecipados para apoiar decisões de rebalanceamento.

Limitação importante: a versão atual é `v1_dev`. Ela foi executada em ambiente local, não devendo ser utilizada como modelo operacional pronto. O próprio notebook registra limitações de volume, restrição de memória para tuning completo e recall ainda baixo para eventos críticos.

### 3. Frente Analytics e ROI de Negócio

O notebook `07_roi_engine.ipynb` conecta a previsão operacional com impacto financeiro. Ele consome:

- `dados/gold/predictions`: previsões e alertas gerados pelo modelo.
- `dados/gold/dim_stations`: metadados e segmentação das estações.
- `dados/gold/fact_trips`: viagens reais para cálculo de volume e rotatividade.

A partir disso, calcula KPIs de negócio:

- **Taxa de ruptura de estoque:** proporção de janelas com alerta crítico.
- **Custo de rebalanceamento por viagem:** custo estimado dos despachos dividido pelo volume previsto.
- **Receita potencial recuperada:** estimativa de receita preservada por evitar viagens perdidas.
- **Índice de rotatividade do ativo:** viagens por bicicleta por dia.
- **ROI por estação:** ranking de estações onde o modelo gera maior impacto econômico.

Essa frente é essencial porque evita uma armadilha comum em projetos de dados: parar na métrica técnica do modelo. O projeto passa a responder uma pergunta mais relevante para o negócio: "quanto dinheiro e eficiência operacional a antecipação logística pode gerar?".

### 4. Dashboard para Consumo Executivo e Operacional

O arquivo `notebooks/dashboard_roi.py` implementa um dashboard Streamlit para visualizar os resultados do motor de ROI. A interface apresenta:

- cards de KPIs logísticos e financeiros;
- comparação entre cenário com modelo e cenário reativo sem modelo;
- ranking das 20 estações com maior ROI líquido;
- gráficos de alertas críticos por tier de estação;
- ranking das estações com maior volume de alertas.

O dashboard fecha a frente de "Load" do projeto: os dados processados deixam de ficar apenas em arquivos Delta/Parquet e passam a ser consumidos em uma aplicação voltada para decisão.

## Como executar o projeto

### 1. Clonar o Repositório
Faça o clone do projeto para a sua máquina local e entre na pasta raiz do projeto.

``` bash
git clone git@github.com:anabxalves/citibike-bigdata.git

cd citibike-bigdata
```

### 2. Iniciar o Container Docker
Construa a imagem do Spark e inicie o ambiente em segundo plano executando o comando abaixo.

``` bash
docker compose up -d --build
```

> Na primeira vez, isso pode levar alguns minutos enquanto o Docker baixa as dependências.

### 3. Acessar o Ambiente Interativo
Por questões de segurança, o Jupyter gera um token de acesso único toda vez que o container é iniciado. Para descobrir o seu token e acessar a interface, verifique os logs do container rodando:

``` bash
docker compose logs jupyter
```

Procure no final do log por uma URL parecida com a seguinte:
`http://127.0.0.1:8888/lab?token=abc123def456...`. Copie a o valor descrito após o trecho `token=` e o armazene para ser utilizado como token de login.

Abra seu navegador, acesse `http://localhost:8888` e cole o token na seção de login por senha ou token e você estará dentro do ambiente de desenvolvimento!

### 4. Ordem de Execução do Pipeline
Dentro do JupyterLab, navegue até a pasta notebooks/ e execute os arquivos sequencialmente para reproduzir o pipeline:

1. `01_batch_ingestion.ipynb` (Ingestão Raw para Bronze)
2. `02_event_stream_simulator_linux.ipynb` (Simulação de Streaming)
3. `03_silver_layer.ipynb` (Limpeza, Deduplicação e Enriquecimento)
4. `04_gold_layer.ipynb` (Agregações para Business Intelligence)
5. `05_pyspark_pipeline.ipynb` (Janelas de demanda, médias móveis e alertas)
6. `06_predictive_model.ipynb` (Modelo de Predição)
7. `07_roi_engine.ipynb` (Motor ROI)

### 5. Encerrando o Ambiente
Quando terminar de trabalhar, você pode parar os serviços e liberar a memória da sua máquina. Seus dados estão seguros na pasta local /dados e não serão perdidos.

```bash
docker compose down
```

### 6. Dashboard_roi
Para subir o `dashboard_roi.py`, no terminal do JupyterLab (Menu File -> New -> Terminal), rode:
```bash
streamlit run /home/jovyan/work/notebooks/dashboard_roi.py --server.port 8501 --server.address 0.0.0.0
```

Depois acesse http://localhost:8501 no navegador.

O terminal vai ficar travado (é normal — o Streamlit fica rodando). Para parar, pressione Ctrl+C.

> Observação: antes de abrir o dashboard, execute o notebook `07_roi_engine.ipynb`, pois ele é responsável por gerar os arquivos esperados em `dados/gold/roi/`.

