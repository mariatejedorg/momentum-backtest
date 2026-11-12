"""Tests de `signals.py`: medias móviles, señal de cruce y, sobre todo, ausencia de look-ahead."""

import numpy as np
import pandas as pd

from signals import compute_signal, crossover_points, moving_averages, tradeable_signal


def _series(values) -> pd.Series:
    return pd.Series(list(values), index=pd.bdate_range("2024-01-01", periods=len(values)), dtype=float)


def _random_prices(n_days: int = 400, seed: int = 3) -> pd.Series:
    rng = np.random.default_rng(seed)
    return _series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, size=n_days))))


def _positions(prices: pd.Series, short: int = 5, long: int = 20) -> pd.Series:
    """La cadena completa precio -> posición operable, igual que en main.py."""
    return tradeable_signal(compute_signal(moving_averages(prices, short=short, long=long)))


# ---------------------------------------------------------- medias móviles
def test_moving_averages_match_the_hand_computed_case():
    mas = moving_averages(_series([1, 2, 3, 4, 5]), short=2, long=3)

    # Media de 2: no existe el primer día. Media de 3: no existe los dos primeros.
    assert np.isnan(mas["sma_corta"].iloc[0])
    assert mas["sma_corta"].iloc[1:].tolist() == [1.5, 2.5, 3.5, 4.5]
    assert mas["sma_larga"].iloc[:2].isna().all()
    assert mas["sma_larga"].iloc[2:].tolist() == [2.0, 3.0, 4.0]
    assert mas["precio"].tolist() == [1, 2, 3, 4, 5]


def test_the_moving_average_of_a_constant_price_is_that_price():
    mas = moving_averages(_series([50.0] * 30), short=5, long=10)

    assert mas["sma_corta"].dropna().eq(50.0).all()
    assert mas["sma_larga"].dropna().eq(50.0).all()


# ------------------------------------------------------------------- señal
def test_signal_is_one_only_while_the_short_average_is_above_the_long_one():
    mas = pd.DataFrame({"sma_corta": [1.0, 3.0, 2.0, 5.0], "sma_larga": [2.0, 2.0, 2.0, 4.0]})

    # El empate (2.0 frente a 2.0) no cuenta como cruce: hace falta estar estrictamente por encima.
    assert compute_signal(mas).tolist() == [0, 1, 0, 1]


def test_signal_is_zero_while_the_long_average_does_not_exist_yet():
    signal = compute_signal(moving_averages(_series(range(1, 31)), short=3, long=10))

    assert signal.iloc[:9].eq(0).all()  # una comparación con NaN es falsa: fuera de mercado
    assert signal.iloc[9:].eq(1).all()  # precio siempre al alza: la corta va por encima


def test_a_rising_then_falling_price_enters_and_then_exits():
    prices = _series(list(range(100, 160)) + list(range(160, 100, -1)))
    signal = compute_signal(moving_averages(prices, short=5, long=20))

    assert signal.iloc[25] == 1  # en plena subida, dentro
    assert signal.iloc[-1] == 0  # en plena bajada, fuera


# -------------------------------------------------------------- look-ahead
def test_tradeable_signal_is_the_raw_signal_delayed_one_day():
    raw = pd.Series([0, 1, 1, 0, 1])

    assert tradeable_signal(raw).tolist() == [0, 0, 1, 1, 0]


def _falling_prices_with_a_spike(day: int) -> tuple[pd.Series, pd.Series]:
    """Un precio que baja sin parar (siempre fuera de mercado) y su copia con un
    cierre disparado el día `day`, suficiente para poner la media corta por encima."""
    falling = _series(np.linspace(200.0, 100.0, 120))
    spiked = falling.copy()
    spiked.iloc[day] *= 3.0
    return falling, spiked


def test_the_position_of_a_day_does_not_depend_on_that_days_close():
    day = 80
    falling, spiked = _falling_prices_with_a_spike(day)

    # El cierre disparado del día 80 no se conoce al abrir ese día: la posición sigue en 0...
    assert _positions(falling).iloc[day] == 0
    assert _positions(spiked).iloc[day] == 0
    # ...y es al día siguiente cuando la estrategia reacciona.
    assert _positions(spiked).iloc[day + 1] == 1


def test_changing_future_prices_never_changes_past_positions():
    prices = _random_prices()
    cut = 250
    altered = prices.copy()
    altered.iloc[cut:] = altered.iloc[cut:] * np.linspace(0.2, 5.0, len(prices) - cut)

    original, changed = _positions(prices), _positions(altered)

    # Hasta el día `cut` incluido la posición es idéntica: se decidió con cierres anteriores.
    assert original.iloc[: cut + 1].equals(changed.iloc[: cut + 1])
    assert not original.equals(changed)  # el experimento sí altera el futuro


def test_without_the_one_day_delay_the_same_experiment_would_fail():
    # Control del test anterior: la señal sin desplazar sí "ve" el cierre del propio día.
    day = 80
    falling, spiked = _falling_prices_with_a_spike(day)

    def raw_signal(prices: pd.Series) -> pd.Series:
        return compute_signal(moving_averages(prices, short=5, long=20))

    assert raw_signal(falling).iloc[day] == 0
    assert raw_signal(spiked).iloc[day] == 1  # usarla tal cual sería operar con un dato futuro


# ------------------------------------------------------------------ cruces
def test_crossover_points_mark_entries_and_exits():
    signal = pd.Series([0, 0, 1, 1, 0, 1])

    assert crossover_points(signal).tolist() == [0, 0, 1, 0, -1, 1]


def test_entries_and_exits_alternate_and_differ_by_at_most_one():
    crossover = crossover_points(_positions(_random_prices()))
    events = crossover[crossover != 0].tolist()

    assert all(a != b for a, b in zip(events, events[1:]))
    assert events[0] == 1  # se empieza fuera de mercado: lo primero es una entrada
    assert abs(events.count(1) - events.count(-1)) <= 1
    assert set(events) <= {-1, 1}
