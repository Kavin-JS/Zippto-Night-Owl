<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/dark/hero.svg">
    <img src=".github/readme/light/hero.svg" alt="Night Owl: Are late-night orders making or losing money?" width="100%">
  </picture>
</p>

Are late-night orders making or losing money? This is my analysis of the Zippto Night Owl dataset (India AI Open, Round 2).

**The answer:** losing. Nights lost ₹6.32 lakh in 8 weeks, ₹21.52 per order. Ending the free-delivery waiver and stopping nights in Hyderabad and Gurugram brings them close to break-even.

**[Live dashboard](https://zippto-night-owl-kavinjs.streamlit.app)** · **[Report and CFO memo (PDF)](Zippto_report.pdf)**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/dark/stats.svg">
    <img src=".github/readme/light/stats.svg" alt="340k raw order rows; 16 weeks of orders; 12 business questions; 4 night hours, 00 to 04" width="100%">
  </picture>
</p>

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="Dashboard opening: Zippto loses 21.52 rupees on the average night order" width="100%">
</p>

<p align="center"><sub>The dashboard.</sub></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/dark/card-1.svg">
    <img src=".github/readme/light/card-1.svg" alt="Clean, then answer: DuckDB SQL fixes duplicates, city spellings and mixed time zones first." width="49%">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/dark/card-2.svg">
    <img src=".github/readme/light/card-2.svg" alt="Checked twice: A separate pandas script recomputes the key answers." width="49%">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/dark/card-3.svg">
    <img src=".github/readme/light/card-3.svg" alt="Free-delivery experiment: Night orders per assigned user, free delivery against control." width="49%">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/dark/card-4.svg">
    <img src=".github/readme/light/card-4.svg" alt="Forecast: Four weeks of night demand, with a backtest." width="49%">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/dark/flow.svg">
    <img src=".github/readme/light/flow.svg" alt="From raw orders to the dashboard: Raw CSVs, then DuckDB SQL, then pandas check, then Parquet, then Streamlit" width="100%">
  </picture>
</p>

<a id="files"></a>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/dark/h-01.svg">
    <img src=".github/readme/light/h-01.svg" alt="Files" width="100%">
  </picture>
</p>

| File | What it does |
|---|---|
| [`analysis.sql`](analysis.sql) | Cleaning and the 12 business questions (DuckDB; run from the dataset folder) |
| [`crosscheck.py`](crosscheck.py) | Independent pandas recomputation of all 12 answers |
| [`experiment.py`](experiment.py) | Free-delivery experiment readout |
| [`forecast.py`](forecast.py) | 4-week night demand forecast with backtest |
| [`questions.py`](questions.py) | The query behind each of the 12 answers |
| [`prepare_data.py`](prepare_data.py) | Rebuilds the dashboard data files: `python prepare_data.py zippto_night_owl_v1.1` |
| [`night.py`](night.py) | Experiment readout and the policy simulator, with a self-check: `python night.py` |
| [`ask.py`](ask.py) | "Ask the data": turns a question into SQL by keyword, no LLM. Self-check: `python ask.py` |
| [`app.py`](app.py) | Streamlit dashboard |

The dataset, its definitions and the 12 questions are in [`zippto_night_owl_v1.1/`](zippto_night_owl_v1.1).

<a id="run-the-dashboard"></a>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/dark/h-02.svg">
    <img src=".github/readme/light/h-02.svg" alt="Run the dashboard" width="100%">
  </picture>
</p>

```bash
pip install -r requirements.txt
streamlit run app.py
```

---

<p align="center">
  Night shift analyst: <a href="https://github.com/Kavin-JS">Kavin J S</a>. Free delivery not included.<br>
  <a href="https://kavinjs.me">Portfolio</a> · <a href="https://www.linkedin.com/in/kavinjs/">LinkedIn</a> · <a href="https://leetcode.com/u/kavinjs/">LeetCode</a> · <a href="mailto:kavinjs.dev@gmail.com">Email</a>
</p>
