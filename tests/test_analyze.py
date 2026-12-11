import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from analyze import find_spikes  # noqa: E402


def test_detects_single_spike():
    s = pd.Series([5, 6, 5, 4, 6, 5, 95, 5, 6, 5], dtype=float)
    hits = find_spikes(s, window=5, k=2.5, floor=20)
    assert list(hits[hits].index) == [6]


def test_ignores_noise_below_floor():
    s = pd.Series([1, 2, 1, 2, 1, 2, 9, 2, 1], dtype=float)
    assert not find_spikes(s, window=5, k=2.5, floor=20).any()


def test_flat_series_has_no_spikes():
    s = pd.Series([30.0] * 20)
    assert not find_spikes(s, window=5, k=2.5, floor=20).any()
