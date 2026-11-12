"""Tests de `backtest.py`: la simulación contra casos que se resuelven a mano."""

import numpy as np
import pandas as pd
import pytest

from backtest import count_trades, daily_returns, run_backtest


def _series(values) -> pd.Series:
    return pd.Series(list(values), index=pd.bdate_range("2024-01-01", periods=len(values)), dtype=float)


def _random_prices(n_days: int = 300, seed: int = 5) -> pd.Series:
    rng = np.random.default_rng(seed)
    return _series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, size=n_days))))


def test_daily_returns_match_the_hand_computed_case():
    # 100 -> 110 (+10%) -> 99 (-10%). El primer día no tiene retorno y se deja en 0.
    assert daily_returns(_series([100, 110, 99])).tolist() == pytest.approx([0.0, 0.10, -0.10])


def test_backtest_matches_the_hand_computed_case():
    prices = _series([100, 110, 99, 108.9])
    signal = pd.Series([0, 1, 0, 1], index=prices.index)

    result = run_backtest(prices, signal, capital=1000.0)

    # Dentro el día 2 (+10%), fuera el 3 (se evita el -10%), dentro el 4 (+10%).
    assert result["retorno_estrategia"].tolist() == pytest.approx([0.0, 0.10, 0.0, 0.10])
    assert result["equity_estrategia"].tolist() == pytest.approx([1000.0, 1100.0, 1100.0, 1210.0])
    assert result["equity_benchmark"].tolist() == pytest.approx([1000.0, 1100.0, 990.0, 1089.0])


def test_always_invested_equals_buy_and_hold():
    prices = _random_prices()
    result = run_backtest(prices, pd.Series(1, index=prices.index))

    assert result["equity_estrategia"].to_numpy() == pytest.approx(result["equity_benchmark"].to_numpy())


def test_never_invested_keeps_the_initial_capital():
    prices = _random_prices()
    result = run_backtest(prices, pd.Series(0, index=prices.index), capital=5000.0)

    assert result["equity_estrategia"].eq(5000.0).all()


def test_benchmark_equity_tracks_the_price_exactly():
    prices = _random_prices()
    result = run_backtest(prices, pd.Series(1, index=prices.index), capital=1000.0)

    expected = 1000.0 * prices / prices.iloc[0]
    assert result["equity_benchmark"].to_numpy() == pytest.approx(expected.to_numpy())


def test_days_out_of_the_market_have_exactly_zero_return():
    prices = _random_prices()
    rng = np.random.default_rng(11)
    signal = pd.Series(rng.integers(0, 2, size=len(prices)), index=prices.index)

    result = run_backtest(prices, signal)

    assert result.loc[signal == 0, "retorno_estrategia"].eq(0.0).all()
    in_market = signal == 1
    assert result.loc[in_market, "retorno_estrategia"].equals(result.loc[in_market, "retorno_activo"])


def test_equity_scales_linearly_with_the_initial_capital():
    prices = _random_prices()
    signal = pd.Series(1, index=prices.index)

    small = run_backtest(prices, signal, capital=1.0)["equity_estrategia"]
    large = run_backtest(prices, signal, capital=250.0)["equity_estrategia"]

    assert large.to_numpy() == pytest.approx(250.0 * small.to_numpy())


def test_count_trades_counts_entries_only():
    assert count_trades(pd.Series([0, 1, 0, -1, 1, -1, 0])) == 2
    assert count_trades(pd.Series([0, 0, 0])) == 0
