"""Tests de `metrics.py`: rentabilidad, volatilidad, Sharpe y drawdown contra casos a mano."""

import numpy as np
import pandas as pd
import pytest

from metrics import (
    TRADING_DAYS_PER_YEAR,
    annualized_return,
    annualized_volatility,
    max_drawdown,
    performance_summary,
    sharpe_ratio,
)


def _growing_equity(rate: float, n_years: int) -> pd.Series:
    """Curva de capital que crece exactamente a `rate` anual."""
    days = np.arange(n_years * TRADING_DAYS_PER_YEAR + 1)
    return pd.Series(1000.0 * (1 + rate) ** (days / TRADING_DAYS_PER_YEAR))


def test_annualized_return_is_close_to_the_true_growth_rate():
    assert annualized_return(_growing_equity(0.08, n_years=5)) == pytest.approx(0.08, abs=1e-3)


def test_annualized_return_of_a_flat_curve_is_zero():
    assert annualized_return(pd.Series([1000.0] * 400)) == pytest.approx(0.0)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "annualized_return usa len(equity)/252 como número de años, pero N valores solo "
        "contienen N-1 retornos: sobre exactamente un año el CAGR sale algo por debajo del "
        "real. Mismo hallazgo H1 que en el proyecto 1."
    ),
)
def test_annualized_return_is_exact_over_exactly_one_year():
    assert annualized_return(_growing_equity(0.10, n_years=1)) == pytest.approx(0.10, abs=1e-9)


def test_annualized_volatility_scales_daily_std_by_sqrt_252():
    returns = pd.Series([0.01, -0.01, 0.02, -0.02, 0.0])

    assert annualized_volatility(returns) == pytest.approx(returns.std() * np.sqrt(252))


def test_sharpe_ratio_matches_the_formula_written_out_by_hand():
    rng = np.random.default_rng(2)
    returns = pd.Series(rng.normal(0.0005, 0.01, size=756))
    equity = 1000.0 * (1 + returns).cumprod()

    expected = (annualized_return(equity) - 0.03) / (returns.std() * np.sqrt(252))

    assert sharpe_ratio(returns, equity, risk_free_rate=0.03) == pytest.approx(expected)


def test_sharpe_ratio_falls_when_the_risk_free_rate_rises():
    rng = np.random.default_rng(2)
    returns = pd.Series(rng.normal(0.0005, 0.01, size=756))
    equity = 1000.0 * (1 + returns).cumprod()

    assert sharpe_ratio(returns, equity, risk_free_rate=0.05) < sharpe_ratio(
        returns, equity, risk_free_rate=0.01
    )


def test_sharpe_ratio_of_a_riskless_series_is_zero_not_a_division_by_zero():
    flat = pd.Series([0.0] * 300)

    assert sharpe_ratio(flat, pd.Series([1000.0] * 300)) == 0.0


def test_max_drawdown_matches_the_hand_computed_case():
    # Máximo en 1200, mínimo posterior en 900: caída del 25%.
    assert max_drawdown(pd.Series([1000.0, 1200.0, 900.0, 1100.0])) == pytest.approx(-0.25)


def test_max_drawdown_of_a_rising_curve_is_zero():
    assert max_drawdown(_growing_equity(0.10, n_years=1)) == pytest.approx(0.0)


def test_performance_summary_gathers_the_four_metrics_under_a_label():
    rng = np.random.default_rng(4)
    returns = pd.Series(rng.normal(0.0004, 0.011, size=504))
    equity = 1000.0 * (1 + returns).cumprod()

    summary = performance_summary(returns, equity, "Estrategia")

    assert summary["serie"] == "Estrategia"
    assert summary["rentabilidad_anualizada"] == pytest.approx(annualized_return(equity))
    assert summary["volatilidad_anualizada"] == pytest.approx(annualized_volatility(returns))
    assert summary["sharpe_ratio"] == pytest.approx(sharpe_ratio(returns, equity))
    assert summary["max_drawdown"] == pytest.approx(max_drawdown(equity))
    assert summary["max_drawdown"] <= 0
