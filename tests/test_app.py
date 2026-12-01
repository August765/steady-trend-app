"""Click-through test of the Streamlit app (Streamlit's AppTest), using the saved data snapshot.

Checks that every screen runs without errors, that the default settings show the prospectus numbers,
that a changed scenario works, that bad inputs give a clear message, and that "Reset" restores Table 1.
"""
import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / 'app.py')
TABLE_1 = ['5.27%', '6.64%', '0.57', '-11.4%', '$27,079']


@pytest.fixture
def at(monkeypatch):
    monkeypatch.setenv('STEADY_TREND_OFFLINE', '1')
    return AppTest.from_file(APP, default_timeout=120).run()


def test_default_shows_prospectus_numbers(at):
    assert not at.exception
    assert [m.value for m in at.metric][:5] == TABLE_1
    at.run()                                        # a second run must also work
    assert not at.exception


def test_changed_scenario_and_reset(at):
    at.slider(key='sma').set_value(12)
    at.slider(key='cost_bp').set_value(25)
    at.checkbox(key='use_DBC').uncheck()
    at.select_slider(key='period').set_range('Jan 2010', 'Oct 2026')
    at.run()
    assert not at.exception
    assert any('Your scenario' in m.value for m in at.markdown)
    at.session_state['compare'] = 'S&P 500 (SPY)'
    at.checkbox(key='use_GLD').check()
    at.run()
    assert not at.exception
    at.button[0].click().run()                      # Reset to prospectus settings
    assert not at.exception
    assert [m.value for m in at.metric][:5] == TABLE_1


def test_bad_inputs_give_clear_messages(at):
    for t in ['SPY', 'EFA', 'IEF', 'VNQ', 'DBC']:
        at.checkbox(key=f'use_{t}').uncheck()
    at.run()
    assert not at.exception and 'Choose at least one asset' in at.error[0].value
    at.checkbox(key='use_SPY').check()
    at.select_slider(key='period').set_range('Jan 2025', 'Oct 2026')
    at.run()
    assert not at.exception and 'Fewer than 24 months' in at.error[0].value


def test_lost_benchmark_selection_does_not_crash(at):
    """Regression: dragging a slider could leave the benchmark buttons with no selection (None),
    which crashed the app with a KeyError. The app must fall back to the 40/60 comparison."""
    at.session_state['compare'] = None
    at.run()
    assert not at.exception
    assert [m.value for m in at.metric][:5] == TABLE_1


@pytest.mark.parametrize('sma', [13, 18, 24])
def test_long_moving_average_does_not_crash(at, sma):
    """Regression: a window longer than 12 months makes the sample start after Feb 2007. The prospectus
    rule used for the comparison must then cover the same months, otherwise the app crashed."""
    at.slider(key='sma').set_value(sma).run()
    assert not at.exception
    assert any('Your scenario' in m.value for m in at.markdown)
