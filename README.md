# Zippto Night Owl

Are late-night orders making or losing money?

- `analysis.sql`: cleaning and the 12 business questions (DuckDB; run from the dataset folder)
- `crosscheck.py`: independent pandas recomputation of the key answers
- `experiment.py`: free-delivery experiment readout
- `forecast.py`: 4-week night demand forecast with backtest
- `prepare_data.py <dataset folder>`: rebuilds the dashboard data files
- `app.py`: Streamlit dashboard (`streamlit run app.py`)
