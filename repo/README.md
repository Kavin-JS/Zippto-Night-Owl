# Zippto Night Owl

Are late-night orders making or losing money?

- `analysis.sql`: cleaning and the 12 business questions (DuckDB)
- `experiment.py`: free-delivery experiment readout (needs duckdb, numpy, pandas)
- `prepare_data.py <dataset folder>`: rebuilds the dashboard data
- `app.py`: Streamlit dashboard (`streamlit run app.py`)

Run `analysis.sql` with the DuckDB CLI from inside the dataset folder.
