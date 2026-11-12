"""Prueba de humo: la cadena completa con precios sintéticos escribe gráficos y dashboard en tmp."""

import numpy as np
import pandas as pd
import pytest

import dashboard
import visualize
from backtest import count_trades, run_backtest
from metrics import performance_summary
from signals import compute_signal, crossover_points, moving_averages, tradeable_signal


@pytest.fixture
def pipeline():
    rng = np.random.default_rng(9)
    prices = pd.Series(
        100 * np.exp(np.cumsum(rng.normal(0.0004, 0.012, size=600))),
        index=pd.bdate_range("2022-01-03", periods=600),
    )
    mas = moving_averages(prices, short=20, long=60)
    signal = tradeable_signal(compute_signal(mas))
    crossover = crossover_points(signal)
    result = run_backtest(prices, signal)
    strategy = performance_summary(result["retorno_estrategia"], result["equity_estrategia"], "Estrategia")
    benchmark = performance_summary(result["retorno_activo"], result["equity_benchmark"], "Benchmark")
    return result, mas, crossover, strategy, benchmark, count_trades(crossover)


def test_the_two_charts_are_written_to_the_outputs_folder(pipeline, tmp_path, monkeypatch):
    monkeypatch.setattr(visualize, "OUTPUTS_DIR", tmp_path)
    result, mas, crossover, *_ = pipeline

    visualize.plot_equity_curve(result)
    visualize.plot_price_with_signals(mas, crossover)

    assert sorted(p.name for p in tmp_path.glob("*.png")) == ["curva_capital.png", "precio_senales.png"]


def test_the_dashboard_is_a_single_html_file(pipeline, tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "OUTPUTS_DIR", tmp_path)

    path = dashboard.build_dashboard(*pipeline)

    html = path.read_text(encoding="utf-8")
    assert path == tmp_path / "dashboard.html"
    assert html.lstrip().lower().startswith("<!doctype html>")
    assert "Sharpe" in html
