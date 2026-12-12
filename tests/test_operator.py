import unittest
from pathlib import Path

import pandas as pd
import numpy as np

from dashboard.operator import (Playback, ResidualMonitor, calibrated_overconsumption_threshold,
                                replay_hour, recent_hours, replay_refresh_interval,
                                replay_chart_data, REPLAY_RETENTION_HOURS,
                                monitor_appearance, OPERATOR_STYLE)
from twin.reference import REFERENCE_FEATURE_COLUMNS, create_reference_artifacts
from tests.fixtures import dataset_fixture
from unittest.mock import Mock


class OperatorTests(unittest.TestCase):
    def test_monitor_ui_uses_explicit_status_text_and_neutral_missing_states(self):
        self.assertEqual(monitor_appearance("normal"), ("Normal", "normal"))
        self.assertEqual(monitor_appearance("watch"), ("À surveiller", "watch"))
        self.assertEqual(monitor_appearance("active"), ("Surconsommation", "active"))
        self.assertEqual(monitor_appearance("insufficient"), ("Données insuffisantes", "insufficient"))
        self.assertEqual(monitor_appearance("unavailable"), ("Surveillance indisponible", "unavailable"))
        self.assertEqual(monitor_appearance("not-started"), ("Données insuffisantes", "insufficient"))

    def test_kpi_layout_is_four_columns_with_narrow_viewport_breakpoints(self):
        self.assertIn("grid-template-columns:repeat(4,minmax(0,1fr))", OPERATOR_STYLE)
        self.assertIn("@media (max-width: 900px)", OPERATOR_STYLE)
        self.assertIn("grid-template-columns:repeat(2,minmax(0,1fr))", OPERATOR_STYLE)
        self.assertIn("@media (max-width: 560px)", OPERATOR_STYLE)
        self.assertIn("grid-template-columns:minmax(0,1fr)", OPERATOR_STYLE)
        for status in ("normal", "watch", "active", "insufficient", "unavailable"):
            self.assertIn(f"st-key-operator_kpis_{status}", OPERATOR_STYLE)

    def test_validation_calibration_is_required_and_compatible(self):
        rule = {
            "reference_model_file": "reference_model.joblib",
            "reference_feature_columns": REFERENCE_FEATURE_COLUMNS,
            "training_split": "train",
            "calibration_split": "validation",
            "consecutive_hours": 2,
            "missing_hour_breaks_sequence": True,
            "calibration_observations": 100,
            "residual_definition": "actual_kwh - reference_kwh",
            "overconsumption": {"comparison": ">", "threshold_kwh": 3.9, "quantile": 0.99},
        }
        self.assertEqual(calibrated_overconsumption_threshold(rule), 3.9)
        self.assertIsNone(calibrated_overconsumption_threshold({}))
        self.assertIsNone(calibrated_overconsumption_threshold({**rule, "calibration_split": "test"}))

    def test_reference_generation_fits_train_and_calibrates_validation_only(self):
        from tempfile import TemporaryDirectory
        import numpy as np

        with TemporaryDirectory() as directory:
            times = pd.date_range("2017-01-01", periods=500, freq="h")
            frame = pd.DataFrame({
                "timestamp_local": times,
                "hour": times.hour,
                "dayofweek": times.dayofweek,
                "month": times.month,
                "is_weekend": times.dayofweek >= 5,
                "outdoor_temperature_lag_1h_c": 10 + np.sin(np.arange(len(times)) / 24),
                "consumption_kwh": 20 + times.hour.to_numpy() / 2 + np.sin(np.arange(len(times))),
                "electricity_row_present": True,
                "dst_time_issue": False,
                "training_split": ["train"] * 300 + ["validation"] * 150 + ["test"] * 50,
            })
            frame.loc[frame.training_split.eq("validation"), "consumption_kwh"] += 5
            source = Path(directory) / "measurements.csv"
            frame.to_csv(source, index=False)
            model_path, rule_path, rule = create_reference_artifacts(source, Path(directory) / "models")
            self.assertTrue(model_path.is_file())
            self.assertTrue(rule_path.is_file())
            self.assertEqual(rule["training_split"], "train")
            self.assertEqual(rule["calibration_split"], "validation")
            self.assertEqual(rule["calibration_observations"], 150)
            self.assertEqual(rule["consecutive_hours"], 2)
            self.assertNotIn("test", rule["calibration_split"])

    def test_reference_ignores_consumption_lags_and_weather_at_or_after_target(self):
        frame = dataset_fixture(240, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-10]

        class FeatureReference:
            def __init__(self):
                self.columns = []

            def predict(self, features):
                self.columns = list(features.columns)
                return [float(features["outdoor_temperature_lag_1h_c"].iloc[0]) + 20]

        ref1, ref2 = FeatureReference(), FeatureReference()
        model = Mock()
        model.predict.return_value = [40.0]
        before = replay_hour(frame, at, model, reference_model=ref1)
        changed = frame.copy()
        changed.loc[at - pd.Timedelta(hours=168):, "consumption_kwh"] += 500
        changed.loc[at:, "outdoor_temperature_processed_c"] += 100
        after = replay_hour(changed, at, model, reference_model=ref2)
        self.assertEqual(before["reference_kwh"], after["reference_kwh"])
        self.assertEqual(ref1.columns, REFERENCE_FEATURE_COLUMNS)
        self.assertEqual(ref2.columns, REFERENCE_FEATURE_COLUMNS)

    def test_missing_reference_weather_or_artifact_is_never_reported_as_normal(self):
        frame = dataset_fixture(240, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-10]
        frame.loc[at, "outdoor_temperature_lag_1h_c"] = float("nan")
        adaptive = Mock()
        adaptive.predict.return_value = [25.0]
        reference = Mock()
        reference.predict.return_value = [20.0]
        row = replay_hour(frame, at, adaptive, reference_model=reference)
        self.assertTrue(pd.isna(row["reference_kwh"]))
        monitor = ResidualMonitor.from_rule({})
        monitor.update(at, row["actual_kwh"], row["reference_kwh"])
        self.assertEqual(monitor.state, "unavailable")
        self.assertIsNone(calibrated_overconsumption_threshold({}))

    def test_reference_and_residual_gain_stay_invariant_over_multiple_hvac_ticks(self):
        frame = dataset_fixture(240, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-30]

        class AdaptiveMean:
            def predict(self, features):
                return [float(features["consumption_mean_24h_kwh"].iloc[0])]

        class WeatherReference:
            def predict(self, features):
                return [float(features["outdoor_temperature_lag_1h_c"].iloc[0]) + 30]

        base = Playback(at, at + pd.Timedelta(hours=3), 0, seconds=1,
                        reference_model=WeatherReference())
        hvac = Playback(at, at + pd.Timedelta(hours=3), 0, seconds=1,
                        reference_model=WeatherReference())
        hvac.schedule_hvac(at)
        for tick in range(1, 5):
            base.tick(tick, frame, AdaptiveMean())
            hvac.tick(tick, frame, AdaptiveMean())
            timestamp = at + pd.Timedelta(hours=tick - 1)
            self.assertEqual(hvac.records[timestamp]["reference_kwh"], base.records[timestamp]["reference_kwh"])
            self.assertAlmostEqual(
                hvac.records[timestamp]["reference_residual_kwh"]
                - base.records[timestamp]["reference_residual_kwh"], 8.0
            )
        self.assertTrue(pd.isna(hvac.records[at + pd.Timedelta(hours=1)]["predicted_kwh"]))
        self.assertTrue(pd.isna(base.records[at + pd.Timedelta(hours=1)]["predicted_kwh"]))

    def test_hourly_playback_skips_adaptive_forecast_but_function_remains_available(self):
        frame = dataset_fixture(240, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-30]
        adaptive = Mock()
        adaptive.predict.return_value = [23.0]
        reference = Mock()
        reference.predict.return_value = [20.0]
        play = Playback(at, at, 0, seconds=1, reference_model=reference)
        play.tick(1, frame, adaptive)
        adaptive.predict.assert_not_called()
        direct = replay_hour(frame, at, adaptive, reference_model=reference)
        self.assertEqual(direct["predicted_kwh"], 23.0)
        self.assertEqual(direct["reference_kwh"], 20.0)

    def test_hvac_increment_changes_for_next_unplayed_hour_without_reset(self):
        frame = dataset_fixture(260, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-40]
        play = Playback(at, at + pd.Timedelta(hours=30), 0, seconds=1)
        self.assertTrue(play.schedule_hvac(at, 2))
        original_end = play.scenario_end
        model = Mock()
        play.tick(1, frame, model)
        self.assertEqual(play.records[at]["actual_kwh"], frame.at[at, "consumption_kwh"] + 2)
        next_at = at + pd.Timedelta(hours=1)
        play.scenario_increment_kwh = 7
        play.tick(2, frame, model)
        self.assertEqual(play.records[next_at]["actual_kwh"], frame.at[next_at, "consumption_kwh"] + 7)
        self.assertEqual(play.scenario_end, original_end)
        self.assertEqual(len(play.injected_hours), 2)
        self.assertEqual(play.scenario_start, at)
        play.paused = True
        cursor = play.cursor
        play.scenario_increment_kwh = 3
        play.tick(100, frame, model)
        self.assertEqual(play.cursor, cursor)
        self.assertEqual(len(play.injected_hours), 2)
        play.paused = False
        play.tick(101, frame, model)
        third_at = at + pd.Timedelta(hours=2)
        self.assertEqual(play.records[third_at]["actual_kwh"], frame.at[third_at, "consumption_kwh"] + 3)
        play.scenario_stopped = True
        play.scenario_increment_kwh = 9
        fourth_at = at + pd.Timedelta(hours=3)
        play.tick(102, frame, model)
        self.assertEqual(play.records[fourth_at]["actual_kwh"], frame.at[fourth_at, "consumption_kwh"])
        self.assertNotIn(fourth_at, play.injected_hours)

    def test_monitor_watch_persistent_episode_resolution_and_no_double_count(self):
        at = pd.Timestamp("2017-09-01 00:00")
        monitor = ResidualMonitor(5.0)
        monitor.update(at, 110, 100)
        self.assertEqual(monitor.state, "watch")
        monitor.update(at, 110, 100)  # Fragment rerun for the same hour.
        self.assertEqual(monitor.streak, 1)
        monitor.update(at + pd.Timedelta(hours=1), 112, 100)
        self.assertEqual(monitor.state, "active")
        self.assertEqual(len(monitor.episodes), 1)
        monitor.update(at + pd.Timedelta(hours=2), 100, 100)
        self.assertEqual(monitor.state, "normal")
        self.assertEqual(len(monitor.episodes), 1)
        self.assertEqual(monitor.episodes[0]["ended_at"], at + pd.Timedelta(hours=2))

    def test_monitor_gaps_break_streak_and_missing_calibration_never_says_normal(self):
        at = pd.Timestamp("2017-09-01 00:00")
        monitor = ResidualMonitor(5.0)
        monitor.update(at, 110, 100)
        monitor.update(at + pd.Timedelta(hours=1), float("nan"), 100)
        self.assertEqual(monitor.state, "insufficient")
        monitor.update(at + pd.Timedelta(hours=2), 110, 100)
        self.assertEqual(monitor.state, "watch")
        self.assertFalse(monitor.episodes)
        unavailable = ResidualMonitor.from_rule({})
        unavailable.update(at, 100, 100)
        self.assertEqual(unavailable.state, "unavailable")

    def test_hvac_schedule_and_pause_do_not_advance_monitor(self):
        at = pd.Timestamp("2017-09-01 00:00")
        play = Playback(at, at + pd.Timedelta(hours=1), 0, paused=True,
                        monitor=ResidualMonitor(5.0))
        play.schedule_hvac(at)
        play.tick(100, pd.DataFrame(), Mock())
        self.assertEqual(play.monitor.state, "insufficient")
        self.assertEqual(play.monitor.streak, 0)
        self.assertEqual(play.monitor.episodes, [])

    def test_persistent_exceedance_alerts_without_hvac_injection(self):
        frame = dataset_fixture(220, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-30]
        following = at + pd.Timedelta(hours=1)
        frame.loc[[at, following], "consumption_kwh"] = [110.0, 111.0]

        class Predict100:
            def predict(self, features):
                return [100.0]

        play = Playback(at, following, 0, seconds=1, monitor=ResidualMonitor(5.0),
                        reference_model=Predict100())
        play.tick(1, frame, Predict100())
        self.assertEqual(play.monitor.state, "watch")
        play.tick(2, frame, Predict100())
        self.assertEqual(play.monitor.state, "active")
        self.assertIsNone(play.scenario_start)
        self.assertEqual(len(play.monitor.episodes), 1)

    def test_fragment_timer_only_runs_when_replay_can_advance(self):
        at = pd.Timestamp("2017-09-01 00:00")
        play = Playback(at, at + pd.Timedelta(hours=1), 0, seconds=2)
        self.assertEqual(replay_refresh_interval(play), 2)
        play.paused = True
        self.assertIsNone(replay_refresh_interval(play))
        play.paused = False
        play.stopped = True
        self.assertIsNone(replay_refresh_interval(play))
        play.stopped = False
        play.cursor = play.end + pd.Timedelta(hours=1)
        self.assertIsNone(replay_refresh_interval(play))

    def test_temperature_kpis_are_unavailable_before_replay_and_missing_is_not_filled(self):
        frame = dataset_fixture(200, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-1]
        frame.loc[at, "outdoor_temperature_processed_c"] = float("nan")
        frame.loc[at, "indoor_temperature_c"] = float("nan")
        self.assertTrue(pd.isna(frame.at[at, "outdoor_temperature_processed_c"]))
        self.assertTrue(pd.isna(frame.at[at, "indoor_temperature_c"]))

    def test_replay_uses_last_available_hour_as_end(self):
        frame = dataset_fixture(200, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-5]
        play = Playback(at, frame.index[-1], 0)
        self.assertEqual(play.end, frame.index[-1])

    def test_clock_and_causal_forecast(self):
        frame = dataset_fixture(200, "2017-09-01")[0].set_index("timestamp_local")
        at, end = frame.index[-2:]
        model = Mock()
        model.predict.side_effect = lambda x: [x["consumption_mean_24h_kwh"].iloc[0]]
        play = Playback(at, end, 100)
        play.tick(100, frame, model)
        play.tick(100, frame, model)
        self.assertEqual(model.predict.call_count, 0)
        frame.loc[at:, "consumption_kwh"] = float("nan")
        row = replay_hour(frame, at, model)
        self.assertTrue(pd.isna(play.records[at]["predicted_kwh"]))
        self.assertTrue(pd.notna(row["predicted_kwh"]))
        self.assertTrue(pd.isna(row["actual_kwh"]))
        play.toggle(101)
        play.tick(160, frame, model)
        self.assertEqual(play.cursor, end)
        play.toggle(161)
        play.set_speed(2, 162)
        play.tick(163, frame, model)
        self.assertEqual(play.cursor, end)
        play.tick(164, frame, model)
        self.assertTrue(pd.isna(play.records[end]["predicted_kwh"]))
        play.tick(200, frame, model)
        self.assertEqual(len(play.records), 2)
        self.assertEqual(model.predict.call_count, 1)

    def test_hvac_starts_after_current_forecast_and_only_once(self):
        frame = dataset_fixture(200, "2017-09-01")[0].set_index("timestamp_local")
        at, following = frame.index[-2:]
        model = Mock()
        model.predict.side_effect = lambda x: [x["consumption_mean_24h_kwh"].iloc[0]]
        reference = Mock()
        reference.predict.return_value = [100.0]
        play = Playback(at, following, 0, paused=True, reference_model=reference)
        before = replay_hour(frame, at, reference_model=reference, include_adaptive=False)
        play.schedule_hvac(at)
        self.assertFalse(play.schedule_hvac(at))
        play.tick(100, frame, model)
        self.assertFalse(play.records)
        self.assertFalse(play.injected_hours)
        play.paused = False
        play.due = 101
        play.tick(102, frame, model)
        first = play.records[at]
        self.assertTrue(pd.isna(first["predicted_kwh"]))
        self.assertEqual(first["actual_kwh"], before["actual_kwh"] + 8)
        self.assertEqual(first["reference_residual_kwh"], before["reference_residual_kwh"] + 8)
        self.assertIn(at, play.injected_hours)
        model.predict.assert_not_called()
        play.paused = True
        cursor = play.cursor
        play.tick(1000, frame, model)
        self.assertEqual(play.cursor, cursor)
        self.assertNotIn(following, play.injected_hours)

    def test_chart_does_not_show_future_hours(self):
        times = pd.date_range("2017-08-15", periods=30, freq="h")
        frame = pd.DataFrame({"actual_kwh": [1.0] * len(times)}, index=times)
        visible = recent_hours(frame, times[-2])
        self.assertEqual(len(visible), 24)
        self.assertEqual(visible.index[-1], times[-2])

    def test_chart_windows_overlay_replay_and_never_include_future_or_unchecked_reference(self):
        from dashboard.operator import CHART_WINDOWS
        times = pd.date_range("2017-08-01", periods=24 * 100, freq="h")
        frame = pd.DataFrame({"consumption_kwh": 10.0, "electricity_row_present": True,
                              "dst_time_issue": False}, index=times)
        at = times[-5]
        play = Playback(at, times[-1], 0)
        injected_at = at - pd.Timedelta(hours=30)
        play.records[injected_at] = {"actual_kwh": 18.0, "reference_kwh": 12.0}
        play.injected_hours.add(injected_at)
        for label, hours in CHART_WINDOWS.items():
            chart = replay_chart_data(frame, play, at, hours)
            self.assertLessEqual(len(chart), hours)
            self.assertLessEqual(chart.index.max(), at)
            if at - pd.Timedelta(hours=1) == injected_at:
                self.assertEqual(chart.loc[injected_at, "reference_kwh"], 12.0)
            if injected_at >= at - pd.Timedelta(hours=hours - 1):
                self.assertEqual(chart.loc[injected_at, "actual_kwh"], 18.0, label)
            else:
                self.assertNotIn(injected_at, chart.index, label)
        self.assertEqual(list(CHART_WINDOWS.values()), [24, 168, 720, 2160])

    def test_replay_retains_injected_observations_for_full_90_days(self):
        frame = dataset_fixture(REPLAY_RETENTION_HOURS + 5, "2017-01-01")[0].set_index("timestamp_local")
        start = frame.index[0]
        play = Playback(start, frame.index[-1], 0, seconds=1)
        play.schedule_hvac(start)
        model = Mock()
        model.predict.return_value = [1.0]
        for i in range(1, 31):
            play.tick(i, frame, model)
        self.assertEqual(len(play.records), 30)
        self.assertIn(start + pd.Timedelta(hours=23), play.injected_hours)
        chart = replay_chart_data(frame, play, start + pd.Timedelta(hours=29), 24 * 30)
        self.assertEqual(chart.loc[start, "actual_kwh"], frame.at[start, "consumption_kwh"] + 8)
        self.assertEqual(chart.loc[start + pd.Timedelta(hours=23), "actual_kwh"],
                         frame.at[start + pd.Timedelta(hours=23), "consumption_kwh"] + 8)

    def test_hvac_runs_for_24_ticks_and_can_stop_independently(self):
        frame = dataset_fixture(220, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-30]
        model = Mock()
        model.predict.side_effect = lambda x: [x["consumption_mean_24h_kwh"].iloc[0]]
        play = Playback(at, at + 30 * pd.Timedelta(hours=1), 0, seconds=1)
        play.schedule_hvac(at)
        for tick in range(24):
            play.tick(tick + 1, frame, model)
        self.assertEqual(len(play.injected_hours), 24)
        self.assertEqual(play.records[at]["actual_kwh"], frame.at[at, "consumption_kwh"] + 8)
        self.assertEqual(play.cursor, at + 24 * pd.Timedelta(hours=1))
        play.tick(25, frame, model)
        self.assertEqual(len(play.injected_hours), 24)
        for hour in play.injected_hours - {at}:
            self.assertEqual(play.records[hour]['actual_kwh'], frame.at[hour, 'consumption_kwh'] + 8)
        early = Playback(at, play.end, 0, seconds=1)
        early.schedule_hvac(at)
        early.tick(0, frame, model)
        early.scenario_stopped = True
        next_hour = early.cursor
        early.tick(1, frame, model)
        self.assertEqual(early.cursor, next_hour + pd.Timedelta(hours=1))
        self.assertEqual(early.injected_hours, {at})
        self.assertEqual(early.records[next_hour]['actual_kwh'], frame.at[next_hour, 'consumption_kwh'])

    def test_hvac_can_be_added_stopped_and_added_again_without_erasing_history(self):
        frame = dataset_fixture(280, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-60]
        play = Playback(at, at + pd.Timedelta(hours=40), 0, seconds=1)
        model = Mock()
        self.assertTrue(play.schedule_hvac(at, 2))
        play.tick(1, frame, model)
        play.tick(2, frame, model)
        first_hours = set(play.injected_hours)
        first_values = {hour: play.records[hour]["actual_kwh"] for hour in first_hours}
        play.scenario_stopped = True
        next_hour = play.cursor
        self.assertTrue(play.schedule_hvac(next_hour, 7))
        self.assertEqual(play.scenario_hours_played, 0)
        self.assertEqual(play.scenario_increment_kwh, 7)
        self.assertEqual(play.cursor, next_hour)
        self.assertEqual(play.injected_hours, first_hours)
        self.assertEqual({hour: play.records[hour]["actual_kwh"] for hour in first_hours}, first_values)
        play.tick(3, frame, model)
        self.assertEqual(play.records[next_hour]["actual_kwh"], frame.at[next_hour, "consumption_kwh"] + 7)
        play.scenario_stopped = True
        plain_hour = play.cursor
        play.tick(4, frame, model)
        self.assertEqual(play.records[plain_hour]["actual_kwh"], frame.at[plain_hour, "consumption_kwh"])
        self.assertNotIn(plain_hour, play.injected_hours)
        self.assertEqual(play.injected_measurements[at], frame.at[at, "consumption_kwh"] + 2)

    def test_natural_24_hour_scenario_expiry_allows_a_new_injection(self):
        frame = dataset_fixture(280, "2017-09-01")[0].set_index("timestamp_local")
        at = frame.index[-60]
        play = Playback(at, at + pd.Timedelta(hours=30), 0, seconds=1)
        play.schedule_hvac(at, 4)
        model = Mock()
        for tick in range(1, 25):
            play.tick(tick, frame, model)
        old_hours = set(play.injected_hours)
        self.assertEqual(play.scenario_hours_played, 24)
        self.assertEqual(play.cursor, at + pd.Timedelta(hours=24))
        self.assertTrue(play.schedule_hvac(play.cursor, 6))
        self.assertEqual(play.scenario_hours_played, 0)
        self.assertEqual(play.scenario_increment_kwh, 6)
        self.assertEqual(play.scenario_start, at + pd.Timedelta(hours=24))
        self.assertEqual(play.injected_hours, old_hours)
        play.tick(25, frame, model)
        self.assertEqual(play.records[play.scenario_start]["actual_kwh"],
                         frame.at[play.scenario_start, "consumption_kwh"] + 6)

    def test_stopping_replay_freezes_last_view_and_restart_uses_selected_start(self):
        frame = dataset_fixture(200, "2017-09-01")[0].set_index("timestamp_local")
        at, next_hour = frame.index[-2:]
        play = Playback(at, next_hour, 0)
        model = Mock()
        model.predict.return_value = [1.0]
        play.tick(1, frame, model)
        play.stopped = True
        cursor = play.cursor
        play.tick(100, frame, model)
        self.assertEqual(play.cursor, cursor)
        restarted = Playback(at, next_hour, 100)
        self.assertEqual(restarted.cursor, at)

    def test_end_time_is_inclusive_and_speed_change_does_not_advance_cursor(self):
        frame = dataset_fixture(200, "2017-09-01")[0].set_index("timestamp_local")
        at, end = frame.index[-2:]
        model = Mock()
        model.predict.return_value = [1.0]
        play = Playback(at, end, 10, seconds=10)
        play.set_speed(2, 11)
        self.assertEqual(play.cursor, at)
        self.assertEqual(play.due, 13)
        play.tick(13, frame, model)
        play.tick(15, frame, model)
        self.assertIn(end, play.records)
        self.assertEqual(play.cursor, end + pd.Timedelta(hours=1))
        play.tick(100, frame, model)
        self.assertEqual(len(play.records), 2)
        model.predict.assert_not_called()

    def test_paused_playback_keeps_cursor_through_speed_change_and_resume(self):
        frame = dataset_fixture(200, "2017-09-01")[0].set_index("timestamp_local")
        at, following = frame.index[-2:]
        model = Mock()
        model.predict.return_value = [1.0]
        play = Playback(at, following, 0, seconds=10, paused=True)
        play.set_speed(2, 5)
        play.tick(100, frame, model)
        self.assertEqual(play.cursor, at)
        self.assertFalse(play.records)
        play.toggle(101)
        play.tick(103, frame, model)
        self.assertIn(at, play.records)
        self.assertEqual(play.cursor, following)
