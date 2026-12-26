"""4-week night-order forecast: day-of-week pattern x recent level, tested on the last 14 days."""
import numpy as np, pandas as pd

def daily(o):
    s = o[o.band == "night"].groupby("date").size()
    s.index = pd.to_datetime(s.index)
    return s.asfreq("D", fill_value=0)

def fit_predict(train, horizon, window=28):
    """Level = mean of last `window` days; weekday factor = weekday mean / overall mean, from the same window."""
    recent = train.iloc[-window:]
    level = recent.mean()
    factor = recent.groupby(recent.index.day_of_week).mean() / level
    idx = pd.date_range(train.index[-1] + pd.Timedelta(days=1), periods=horizon)
    return pd.Series([level * factor[d.day_of_week] for d in idx], index=idx)

def backtest(s, holdout=14):
    train, test = s.iloc[:-holdout], s.iloc[-holdout:]
    model = fit_predict(train, holdout)
    naive = pd.Series(train.iloc[-7:].values.tolist() * 2, index=test.index)  # same weekday last week
    mape = lambda p: float((abs(p - test) / test).mean() * 100)
    return mape(model), mape(naive), test, model

if __name__ == "__main__":
    o = pd.read_parquet("orders.parquet")
    s = daily(o)
    m, n, _, _ = backtest(s)
    print(f"Holdout MAPE: model {m:.1f}%  naive {n:.1f}%")
    f = fit_predict(s, 28)
    print(f"Next 28 days: {f.sum():,.0f} night orders ({f.mean():,.0f}/day) vs last 28 days {s.iloc[-28:].sum():,.0f}")
    print(f.round(0).to_string())
