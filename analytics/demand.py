"""Roll up relative-interest exports without pooling separate normalization scales."""

import pandas as pd


def aggregate_interest(frame, frequency):
    """Average valid index values by days overlapped in calendar periods."""
    columns = ["term", "period", "interest", "observed_days"]
    days = []
    for row in frame.itertuples():
        if pd.isna(row.value):
            continue
        for day in pd.date_range(row.interval_start, row.interval_end):
            days.append((row.term, day, row.value))
    if not days:
        return pd.DataFrame(columns=columns)
    daily = pd.DataFrame(days, columns=["term", "date", "value"])
    if daily.duplicated(["term", "date"]).any():
        raise ValueError("Interest roll-ups require one nonoverlapping export and geography")
    daily["period"] = daily["date"].dt.to_period(frequency).dt.start_time
    return daily.groupby(["term", "period"], as_index=False).agg(
        interest=("value", "mean"), observed_days=("value", "size")
    )[columns]


def seasonality(monthly):
    """Average substantially covered month-year indices with each year weighted equally."""
    monthly = monthly.copy()
    monthly = monthly[monthly["observed_days"] >= monthly["period"].dt.days_in_month * 0.8].copy()
    monthly["month"] = monthly["period"].dt.month
    return monthly.groupby(["term", "month"], as_index=False).agg(
        interest=("interest", "mean"), covered_years=("period", "size")
    )
