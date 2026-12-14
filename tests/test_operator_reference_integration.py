"""Integration checks for the operator replay, using the local PFE exports."""
import json
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from dashboard.operator import Playback, ResidualMonitor, night_offsets, replay_chart_data
from twin.reference import reference_features


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "outputs/dataset/measurements.csv"
MODELS = ROOT / "outputs/models"


@unittest.skipUnless(all(path.is_file() for path in (
    DATA, MODELS / "reference_model.joblib", MODELS / "reference_alert_rule.json"
)), "Requires the local PFE dataset and reference artifacts")
class OperatorReferenceIntegrationTests(unittest.TestCase):
    def test_august_replay_preserves_meter_and_reference_with_optional_hvac(self):
        frame = pd.read_csv(DATA, parse_dates=["timestamp_local"]).set_index("timestamp_local")
        model = joblib.load(MODELS / "reference_model.joblib")["model"]
        rule = json.loads((MODELS / "reference_alert_rule.json").read_text(encoding="utf-8"))
        end = pd.Timestamp("2017-08-19 18:00")
        times = pd.date_range(end=end, periods=168, freq="h")
        expected = model.predict(reference_features(frame.loc[times]))
        offsets = night_offsets(frame, times[0], model)
        prior = frame.loc[frame.index < times[0]]
        self.assertEqual(offsets, night_offsets(prior, times[0], model))
        self.assertEqual(set(offsets), {22, 23, *range(7)})
        expected += np.array([offsets.get(at.hour, 0) for at in times])
        event = pd.Timestamp("2017-08-14 02:00")
        for injected in (False, True):
            with self.subTest(injected=injected):
                play = Playback(times[0], end, 0, seconds=1, reference_model=model,
                                monitor=ResidualMonitor.from_rule(rule), night_offsets_kwh=offsets)
                if injected:
                    play.schedule_hvac(event, 8)
                states = []
                for tick, at in enumerate(times):
                    play.tick(tick, frame, None)
                    states.append(play.monitor.state)
                chart = replay_chart_data(frame, play, end, 168)
                measured = frame.loc[times, "consumption_kwh"].copy()
                if injected:
                    measured.loc[event:play.scenario_end] += 8
                np.testing.assert_allclose(chart.actual_kwh, measured)
                np.testing.assert_allclose(chart.reference_kwh, expected)
                above = measured - expected > play.monitor.threshold_kwh
                active = above & above.shift(fill_value=False)
                np.testing.assert_array_equal(np.array(states) == "active", active)

    def test_insufficient_prior_history_uses_raw_reference(self):
        frame = pd.read_csv(DATA, parse_dates=["timestamp_local"]).set_index("timestamp_local")
        model = joblib.load(MODELS / "reference_model.joblib")["model"]
        start = pd.Timestamp("2017-08-14 02:00")
        frame = frame.loc[start - pd.Timedelta(days=13):start]
        offsets = night_offsets(frame, start, model)
        self.assertEqual(offsets, {})
        play = Playback(start, start, 0, reference_model=model, night_offsets_kwh=offsets)
        play.tick(0, frame, None)
        raw = model.predict(reference_features(frame.loc[[start]]))[0]
        self.assertAlmostEqual(play.records[start]["reference_kwh"], raw)
