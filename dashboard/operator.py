"""Vue quotidienne du gestionnaire. Les mesures ne sont pas en direct."""
from math import isfinite
from html import escape
import json

import altair as alt
import pandas as pd
import streamlit as st

from dataclasses import dataclass, field
from time import monotonic

import joblib
import numpy as np

from twin.replay import hourly_features
from twin.reference import REFERENCE_FEATURE_COLUMNS, REFERENCE_MODEL_FILE

HOUR = pd.Timedelta(hours=1)
DEFAULT_HVAC_INCREMENT_KWH = 8
HVAC_DURATION_HOURS = 24
CHART_WINDOWS = {"24 h": 24, "7 jours": 24 * 7, "30 jours": 24 * 30, "90 jours": 24 * 90}
REPLAY_RETENTION_HOURS = 24 * 90
MONITOR_APPEARANCE = {
    "normal": ("Normal", "normal"),
    "watch": ("À surveiller", "watch"),
    "active": ("Surconsommation", "active"),
    "insufficient": ("Données insuffisantes", "insufficient"),
    "unavailable": ("Surveillance indisponible", "unavailable"),
}

OPERATOR_STYLE = """<style>
.stApp {background:radial-gradient(ellipse at 18% 0%,#142932 0%,#0b1318 48%,#0b1318 100%);}
.block-container {max-width:1500px;padding-top:2rem;}
header[data-testid="stHeader"] {background:transparent;}
@media (max-width: 640px) {
  .block-container {padding-top:1.25rem;}
}
[data-testid="stMetric"] {background:linear-gradient(145deg,#17262e,#111c23);border:1px solid #2a3e47;border-radius:16px;padding:17px 20px;box-shadow:0 8px 26px #0003;}
[data-testid="stMetricLabel"] {color:#b4c8ce!important}
[data-testid="stMetricValue"] {color:#f0f7f8}
.st-key-operator_kpis_normal [data-testid="stMetric"] {border:2px solid #35bd8a!important;}
.st-key-operator_kpis_watch [data-testid="stMetric"] {border:2px solid #e9a23b!important;}
.st-key-operator_kpis_active [data-testid="stMetric"] {border:2px solid #e35151!important;}
.st-key-operator_kpis_insufficient [data-testid="stMetric"],
.st-key-operator_kpis_unavailable [data-testid="stMetric"] {border:2px solid #596872!important;}
[class*="st-key-operator_kpis"] [data-testid="stHorizontalBlock"] {display:grid!important;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem;}
[class*="st-key-operator_kpis"] [data-testid="stColumn"] {width:auto!important;min-width:0!important;flex:initial!important;}
@media (max-width: 900px) {
  [class*="st-key-operator_kpis"] [data-testid="stHorizontalBlock"] {grid-template-columns:repeat(2,minmax(0,1fr));}
}
@media (max-width: 560px) {
  [class*="st-key-operator_kpis"] [data-testid="stHorizontalBlock"] {grid-template-columns:minmax(0,1fr);}
}
.operator-status {display:inline-flex;align-items:center;gap:.5rem;padding:.38rem .75rem;border:1px solid;border-radius:999px;font-weight:650;font-size:.9rem;}
.operator-status.normal {color:#73e0b0;background:#10271f;border-color:#287b5d;}
.operator-status.watch {color:#ffd083;background:#2b2112;border-color:#95631c;}
.operator-status.active {color:#ffaaa4;background:#301918;border-color:#a43c38;}
.operator-status.insufficient,.operator-status.unavailable {color:#c1cbd0;background:#202a30;border-color:#55636b;}
.operator-status details {display:inline-block;}
.operator-status summary {cursor:pointer;text-decoration:underline;text-underline-offset:3px;}
.operator-status .why {max-width:620px;margin-top:.65rem;padding:.8rem 1rem;border:1px solid #75413d;border-radius:12px;background:#211b1c;color:#e8d9d7;font-weight:400;white-space:normal;}
.operator-status .why p {margin:.2rem 0 .55rem;}
[data-testid="stSidebar"] {background:linear-gradient(180deg,#121f26,#0d171d);border-right:1px solid #283c45}
[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"] {background:linear-gradient(150deg,#172a30,#111d24);border-color:#36544f;border-radius:18px;box-shadow:0 12px 35px #0004}
h1,h2,h3 {color:#e8f2f3;letter-spacing:-.02em}
[data-testid="stCaptionContainer"] {color:#9db3bb}
button[kind="primary"] {background:linear-gradient(100deg,#177d69,#279b83);border:0}
</style>"""


def finite(value):
    return pd.notna(value) and isfinite(float(value))


def number(value, unit=""):
    return f"{float(value):.1f}".replace(".", ",") + unit if finite(value) else "Non disponible"


def monitor_appearance(state):
    return MONITOR_APPEARANCE.get(state, MONITOR_APPEARANCE["insufficient"])


def recent_hours(frame, at):
    """Use only the last 24 clock hours through the replay cursor, inclusive."""
    return frame.loc[(frame.index > at - pd.Timedelta(hours=24)) & (frame.index <= at)]


def draw_chart(frame, simulated=False):
    label = "Consommation (dont simulation HVAC)" if simulated else "Consommation mesurée"
    labels = {"actual_kwh": label, "reference_kwh": "Référence attendue"}
    colors = ["#69e0bd", "#a9b5ff"]
    points = frame[list(labels)].rename(columns=labels).rename_axis("hour").reset_index()
    points = points.melt("hour", var_name="curve", value_name="kwh")
    if points["kwh"].dropna().empty:
        st.info("Aucune mesure exploitable sur cette période.")
        return
    chart = alt.Chart(points).mark_line(strokeWidth=2.8, point=True).encode(
        x=alt.X("hour:T", title=None, axis=alt.Axis(format="%d/%m %H h", tickCount=6)),
        y=alt.Y("kwh:Q", title="Énergie (kWh)", scale=alt.Scale(zero=True)),
        color=alt.Color("curve:N", title=None, scale=alt.Scale(domain=list(labels.values()), range=colors),
                        legend=alt.Legend(orient="bottom")),
        tooltip=[alt.Tooltip("hour:T", title="Heure du bâtiment", format="%d/%m %H:%M"),
                 alt.Tooltip("curve:N", title="Série"), alt.Tooltip("kwh:Q", title="kWh", format=".2f")],
    ).properties(height=285)
    st.altair_chart(chart, width="stretch", key="replay_energy_chart")


def valid_energy(frame):
    energy = frame["consumption_kwh"]
    valid = (np.isfinite(energy) & energy.ge(0)
             & frame["electricity_row_present"].fillna(False)
             & ~frame["dst_time_issue"].fillna(True))
    return energy.where(valid)


def night_offsets(frame, start, model):
    """Median residual at the same local hour, frozen before replay starts."""
    history = frame.loc[(frame.index >= start - pd.Timedelta(days=21))
                        & (frame.index < start)
                        & ((frame.index.hour >= 22) | (frame.index.hour < 7))]
    energy = valid_energy(history)
    features = history[REFERENCE_FEATURE_COLUMNS].astype(float)
    usable = energy.notna() & np.isfinite(features).all(axis=1)
    if not usable.any():
        return {}
    residual = energy[usable] - model.predict(features.loc[usable])
    by_hour = residual.groupby(residual.index.hour)
    return by_hour.median()[by_hour.count() >= 14].to_dict()


def calibrated_overconsumption_threshold(rule):
    """Return the compatible reference threshold, or None if uncalibrated."""
    try:
        over = rule["overconsumption"]
        threshold = float(over["threshold_kwh"])
        if (rule.get("calibration_split") != "validation"
                or rule.get("training_split") != "train"
                or rule.get("consecutive_hours") != 2
                or rule.get("missing_hour_breaks_sequence") is not True
                or over.get("comparison") != ">"
                or over.get("quantile") != 0.99
                or rule.get("residual_definition") != "actual_kwh - reference_kwh"
                or rule.get("reference_model_file") != REFERENCE_MODEL_FILE
                or rule.get("reference_feature_columns") != REFERENCE_FEATURE_COLUMNS
                or rule.get("calibration_observations", 0) < 1
                or not isfinite(threshold) or threshold <= 0):
            return None
        return threshold
    except (KeyError, TypeError, ValueError):
        return None


@dataclass
class ResidualMonitor:
    threshold_kwh: float | None
    streak: int = 0
    previous_exceeded_at: pd.Timestamp | None = None
    active_episode: dict | None = None
    episodes: list = field(default_factory=list)
    state: str = "insufficient"
    latest: dict = field(default_factory=dict)
    last_processed_at: pd.Timestamp | None = None

    @classmethod
    def from_rule(cls, rule):
        return cls(calibrated_overconsumption_threshold(rule))

    def update(self, at, actual, reference):
        at = pd.Timestamp(at)
        if self.last_processed_at is not None and at <= self.last_processed_at:
            return
        self.last_processed_at = at
        if self.threshold_kwh is None:
            self.state = "unavailable"
            self.latest = {"timestamp": at}
            return
        if not finite(actual) or not finite(reference):
            self.streak = 0
            self.previous_exceeded_at = None
            self.state = "insufficient"
            self.latest = {"timestamp": at}
            return

        residual = float(actual) - float(reference)
        self.latest = {
            "timestamp": at,
            "actual_kwh": float(actual),
            "reference_kwh": float(reference),
            "residual_kwh": residual,
        }
        exceeded = residual > self.threshold_kwh
        consecutive = self.previous_exceeded_at == at - HOUR
        if exceeded:
            self.streak = self.streak + 1 if consecutive else 1
            self.previous_exceeded_at = at
            if self.streak >= 2 or self.active_episode is not None:
                if self.active_episode is None:
                    episode = {
                        "started_at": at - HOUR,
                        "raised_at": at,
                        "last_at": at,
                        "hours": 2,
                    }
                    self.episodes.append(episode)
                    self.active_episode = episode
                else:
                    self.active_episode["last_at"] = at
                    self.active_episode["hours"] += 1
                self.state = "active"
            else:
                self.state = "watch"
        else:
            self.streak = 0
            self.previous_exceeded_at = at
            if self.active_episode is not None:
                self.active_episode["ended_at"] = at
                self.active_episode["resolution"] = "Retour sous le seuil calibré"
                self.active_episode = None
            self.state = "normal"

    def snapshot(self):
        return {
            "state": self.state if self.threshold_kwh is not None else "unavailable",
            "threshold_kwh": self.threshold_kwh,
            "latest": self.latest,
            "streak": self.streak,
            "active_episode": self.active_episode,
            "episodes": self.episodes,
        }


@dataclass
class Playback:
    cursor: pd.Timestamp
    end: pd.Timestamp
    due: float
    seconds: int = 10
    paused: bool = False
    records: dict = field(default_factory=dict)
    scenario_start: pd.Timestamp | None = None
    scenario_end: pd.Timestamp | None = None
    injected_hours: set = field(default_factory=set)
    injected_measurements: dict = field(default_factory=dict)
    stopped: bool = False
    scenario_stopped: bool = False
    monitor: ResidualMonitor | None = None
    reference_model: object | None = None
    scenario_increment_kwh: int = DEFAULT_HVAC_INCREMENT_KWH
    scenario_hours_played: int = 0
    night_offsets_kwh: dict = field(default_factory=dict)

    def schedule_hvac(self, start, increment_kwh=DEFAULT_HVAC_INCREMENT_KWH):
        active = (self.scenario_start is not None and not self.scenario_stopped
                  and not self.stopped and self.cursor <= self.end
                  and self.cursor <= self.scenario_end)
        if active:
            return False
        self.scenario_start = pd.Timestamp(start)
        self.scenario_end = self.scenario_start + (HVAC_DURATION_HOURS - 1) * HOUR
        self.scenario_increment_kwh = int(increment_kwh)
        self.scenario_hours_played = 0
        self.scenario_stopped = False
        return True

    def toggle(self, now):
        self.paused = not self.paused
        self.due = now + self.seconds

    def set_speed(self, seconds, now):
        self.seconds = seconds
        self.due = now + seconds

    def tick(self, now, frame, model):
        if self.paused or self.stopped or now < self.due or self.cursor > self.end:
            return
        at = self.cursor
        row = replay_hour(frame, at, model, self.injected_measurements, self.reference_model,
                          include_adaptive=False)
        if at.hour in self.night_offsets_kwh and finite(row["reference_kwh"]):
            row["reference_kwh"] = max(0.0, row["reference_kwh"] + self.night_offsets_kwh[at.hour])
            row["reference_residual_kwh"] = row["actual_kwh"] - row["reference_kwh"]
        if self.scenario_start is not None and not self.scenario_stopped and self.scenario_start <= at <= self.scenario_end:
            row["actual_kwh"] = row["actual_kwh"] + self.scenario_increment_kwh if finite(row["actual_kwh"]) else np.nan
            self.injected_measurements[at] = row["actual_kwh"]
            row["residual_kwh"] = row["actual_kwh"] - row["predicted_kwh"] if finite(row["actual_kwh"]) and finite(row["predicted_kwh"]) else np.nan
            row["reference_residual_kwh"] = row["actual_kwh"] - row["reference_kwh"] if finite(row["actual_kwh"]) and finite(row["reference_kwh"]) else np.nan
            self.injected_hours.add(at)
            self.scenario_hours_played += 1
        self.records[at] = row
        if self.monitor is not None:
            self.monitor.update(at, row["actual_kwh"], row["reference_kwh"])
        self.cursor += HOUR
        self.due = now + self.seconds
        revealed = sorted(self.records)
        if len(revealed) > REPLAY_RETENTION_HOURS:
            del self.records[revealed[0]]


@st.cache_resource
def load_model(path, modified):
    return joblib.load(path)["model"]


@st.cache_resource
def load_reference_model(path, modified):
    artifact = joblib.load(path)
    if (artifact.get("training_split") != "train"
            or artifact.get("feature_columns") != REFERENCE_FEATURE_COLUMNS):
        raise ValueError("L’artefact de référence doit correspondre aux variables train validées")
    return artifact["model"]


def render_operator(data, building_id, root):
    st.markdown(OPERATOR_STYLE, unsafe_allow_html=True)
    building = data.measurements.loc[data.measurements["building_id"].eq(building_id)]
    if building.empty:
        st.info("Aucune mesure pour ce bâtiment.")
        return
    frame = building.set_index("timestamp_local").sort_index().asfreq("h")
    key = (str(root), building_id, data.exports_updated_at)
    if st.session_state.get("operator_source") != key:
        st.session_state.operator_source = key
        st.session_state.pop("playback", None)
        st.session_state.pop("hvac_pending", None)
    # Le modèle publié a été ajusté sur les partitions antérieures au test.
    dates = frame.index[frame.training_split.eq("test")]
    with st.sidebar:
        speed = st.selectbox("Secondes par heure simulée", [1, 2, 5, 10, 30, 60], index=3, key="replay_speed")
    with st.sidebar:
        scenario_status_slot = scenario_panel()
    reference_model_path = root / "outputs/models" / REFERENCE_MODEL_FILE
    reference_model, reference_error = None, None
    if reference_model_path.is_file():
        try:
            reference_model = load_reference_model(
                reference_model_path, reference_model_path.stat().st_mtime_ns
            )
        except Exception as error:
            reference_error = str(error)
    else:
        reference_error = "Artefact reference_model.joblib absent."
    rule_path = root / "outputs/models/reference_alert_rule.json"
    reference_rule = None
    try:
        reference_rule = json.loads(rule_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        reference_error = reference_error or str(error)
    if calibrated_overconsumption_threshold(reference_rule or {}) is None:
        reference_model = None
        reference_error = reference_error or "Règle de référence non calibrée ou incompatible."
    if reference_model is None:
        reference_rule = None
    panel(frame, dates, reference_model_path, speed, None, reference_rule,
          None, data.exports_updated_at, reference_model,
          reference_error, scenario_status_slot)


def replay_refresh_interval(play):
    """Only schedule a fragment refresh when a running replay can advance."""
    if play is None or play.stopped or play.paused or play.cursor > play.end:
        return None
    return play.seconds


def replay_hour(frame, at, model=None, revealed=None, reference_model=None,
                include_adaptive=True):
    issue = frame.at[at, "dst_time_issue"]
    forecast = np.nan
    reference = np.nan
    if reference_model is not None and pd.notna(issue) and not issue:
        reference_row = pd.DataFrame([{
            "hour": at.hour,
            "dayofweek": at.dayofweek,
            "month": at.month,
            "is_weekend": at.dayofweek >= 5,
            # Prepared with causal weather imputation from H-1 or earlier.
            "outdoor_temperature_lag_1h_c": frame.at[at, "outdoor_temperature_lag_1h_c"],
        }], columns=REFERENCE_FEATURE_COLUMNS)
        if np.isfinite(reference_row.to_numpy(dtype=float)).all():
            reference = float(reference_model.predict(reference_row)[0])
    if include_adaptive and model is not None and pd.notna(issue) and not issue:
        history = frame.loc[at - 168 * HOUR:at - HOUR]
        energy = valid_energy(history)
        if revealed:
            for timestamp, value in revealed.items():
                if timestamp in energy.index:
                    energy.loc[timestamp] = value
        features = hourly_features(at, energy, history["outdoor_temperature_processed_c"])
        if np.isfinite(features.to_numpy(dtype=float)).all():
            forecast = float(model.predict(features)[0])
    actual = valid_energy(frame.loc[[at]]).iloc[0]
    return {
        "actual_kwh": actual,
        "predicted_kwh": forecast,
        "residual_kwh": actual - forecast,
        "reference_kwh": reference,
        "reference_residual_kwh": actual - reference if finite(actual) and finite(reference) else np.nan,
    }


def panel(frame, dates, path, speed=10, forecast_model=None, reference_rule=None,
          model_error=None, exports_updated_at=None, reference_model=None,
          reference_error=None, scenario_status_slot=None):
    reading_slot = st.empty()
    start = None
    play = st.session_state.get("playback")
    controls_hidden = play is not None and not play.stopped
    if len(dates) and not controls_hidden:
        initial_start = st.session_state.get("replay_start")
        initial_start = initial_start if initial_start in dates else dates[0]
        controls = st.columns(2)
        start_day = controls[0].date_input("Date de début", initial_start.date(),
                                          min_value=dates[0].date(), max_value=dates[-1].date(), key="replay_start_day")
        start_times = dates[dates.date == start_day]
        start_default = initial_start if initial_start.date() == start_day else (start_times[0] if len(start_times) else None)
        start = controls[1].selectbox("Heure de début", start_times.tolist(), index=(start_times.tolist().index(start_default) if start_default in start_times.tolist() else 0),
                                      format_func=lambda t: t.strftime("%H:%M"), key="replay_start_time") if len(start_times) else None
        if start is not None:
            st.session_state.replay_start = pd.Timestamp(start)
        now = monotonic()
        launch_disabled = (start is None or reference_model is None
                           or calibrated_overconsumption_threshold(reference_rule or {}) is None)
        calibrate_nights = st.checkbox(
            "Calibrer la référence nocturne sur les 21 jours précédents", value=True,
            key="calibrate_replay_nights",
            help="De 22 h à 6 h incluses, la médiane des écarts à la même heure est figée au départ "
                 "(14 mesures valides minimum par heure). Désactivez si un incident est suspecté "
                 "pendant la période de calibration.",
        )
        if st.button("Lancer", disabled=launch_disabled, key="replay_launch"):
            play = Playback(pd.Timestamp(start), pd.Timestamp(dates[-1]), now, speed)
            play.monitor = ResidualMonitor.from_rule(reference_rule or {})
            play.reference_model = reference_model
            if calibrate_nights:
                play.night_offsets_kwh = night_offsets(frame, start, reference_model)
            if st.session_state.pop("hvac_pending", False):
                play.schedule_hvac(start, st.session_state.get("hvac_increment_kwh", DEFAULT_HVAC_INCREMENT_KWH))
            st.session_state.playback = play
            st.rerun(scope="app")
    else:
        now = monotonic()
    if play:
        if speed != play.seconds:
            play.set_speed(speed, now)
        active = not play.stopped and play.cursor <= play.end
        if not play.stopped:
            if active:
                pause_col, stop_col, _ = st.columns(3)
                if pause_col.button("Reprendre" if play.paused else "Pause", key="replay_pause"):
                    play.toggle(now)
                    st.rerun(scope="app")
            else:
                st.caption("Fin du rejeu.")
                stop_col = st
            if stop_col.button("Arrêter le rejeu", key="replay_stop"):
                play.stopped = True
                play.paused = False
                if play.scenario_start is not None and play.cursor <= play.scenario_end:
                    play.scenario_stopped = True
                st.rerun(scope="app")
    chart_window = st.selectbox("Fenêtre du graphique", list(CHART_WINDOWS), index=0,
                                key="replay_chart_window")
    chart_slot = st.empty()
    tick_interval = replay_refresh_interval(play)
    running = tick_interval is not None
    last_cursor = None

    def refresh_readings():
        nonlocal last_cursor
        if running:
            now = monotonic()
            scenario_ends = (
                play.scenario_end is not None
                and not play.scenario_stopped
                and play.cursor == play.scenario_end
            )
            # Browser timers can arrive slightly early; do not skip a whole interval.
            if now + 0.1 >= play.due and play.cursor <= play.end:
                play.tick(max(now, play.due), frame, None)
                if play.cursor > play.end or scenario_ends:
                    st.rerun(scope="app")
            if last_cursor == play.cursor:
                return
            last_cursor = play.cursor
        with reading_slot.container():
            render_readings(frame, play, start, exports_updated_at,
                            reference_rule, reference_error)
        with chart_slot.container():
            render_replay_chart(frame, dates, path, play, model_error, chart_window)
        if scenario_status_slot is not None:
            write_scenario_status(scenario_status_slot)

    if running:
        st.fragment(run_every=tick_interval)(refresh_readings)()
    else:
        refresh_readings()


def render_readings(frame, play, start, exports_updated_at=None,
                    reference_rule=None, reference_error=None):
    time_slot = st.empty()
    if play and play.night_offsets_kwh:
        st.caption(f"Référence nocturne calibrée au départ sur 21 jours · "
                   f"{len(play.night_offsets_kwh)}/9 heures locales couvertes. "
                   "Correction figée pour tout le rejeu.")
    elif play:
        st.caption("Référence nocturne du modèle · aucune correction locale appliquée.")
    monitor = play.monitor.snapshot() if play and play.monitor else ResidualMonitor.from_rule(reference_rule or {}).snapshot()
    metric_container = f"operator_kpis_{monitor['state']}"
    metrics = st.container(key=metric_container).columns(4)
    row = {}
    if play and play.records:
        at = max(play.records)
        row = play.records[at]
    elif play:
        at = play.cursor
    else:
        at = start
    if at is not None:
        time_slot.markdown(f"## {at:%d/%m/%Y} - {at:%H:%M}")
    else:
        time_slot.markdown("## —")
    for col, label, field_name in zip(metrics[:3],
            ("Consommation sur l'heure", "Référence attendue", "Écart à la référence"),
            ("actual_kwh", "reference_kwh", "reference_residual_kwh")):
        col.metric(label, number(row.get(field_name), " kWh") if row else "—")
    temperature_row = frame.loc[at] if row else None
    outdoor = temperature_row.get("outdoor_temperature_processed_c") if temperature_row is not None else None
    metrics[3].metric("Température extérieure", number(outdoor, " °C") if finite(outdoor) else "-")
    if temperature_row is not None and finite(outdoor):
        if pd.notna(temperature_row.get("temperature_imputed")) and temperature_row["temperature_imputed"]:
            metrics[3].caption("Estimée")
    render_monitor_status(play, reference_rule, reference_error)
def render_monitor_status(play, reference_rule=None, reference_error=None):
    monitor = play.monitor.snapshot() if play and play.monitor else ResidualMonitor.from_rule(reference_rule or {}).snapshot()
    if monitor is None or monitor["state"] == "unavailable":
        st.info(f"Surveillance indisponible — référence calibrée absente ou incompatible ({reference_error or 'seuil de validation non disponible'}).")
        return
    state, latest = monitor["state"], monitor["latest"]
    if state == "insufficient":
        if latest:
            st.info("Données insuffisantes - référence ou mesure horaire manquante; aucune conclusion normale ou alerte n'est émise.")
        else:
            st.info("Données insuffisantes — lancez le rejeu pour évaluer une heure avec la règle calibrée.")
    elif state == "watch":
        st.warning(
            f"Écart à surveiller · mesuré {latest['actual_kwh']:.1f} kWh, référence attendue "
            f"{latest['reference_kwh']:.1f} kWh, écart {latest['residual_kwh']:+.1f} kWh "
            f"(seuil calibré {monitor['threshold_kwh']:+.1f} kWh). Une heure observée : confirmer au prochain tic."
        )
    elif state == "active":
        episode = monitor["active_episode"]
        st.error(
            f"Surconsommation à vérifier · {latest['timestamp']:%d/%m %H:%M} · mesuré "
            f"{latest['actual_kwh']:.1f} kWh, référence attendue {latest['reference_kwh']:.1f} kWh, "
            f"écart {latest['residual_kwh']:+.1f} kWh · persistant depuis "
            f"{episode['started_at']:%d/%m %H:%M} ({episode['hours']} h)."
        )
        st.caption("Comparer les relevés et vérifier le compteur, puis contrôler les horaires et consignes CVC. Si l’écart persiste, solliciter le mainteneur. Aucune action automatique n’est déclenchée.")
    elif state == "normal":
        st.success(
            f"Normal pour cette heure · mesuré {latest['actual_kwh']:.1f} kWh, référence attendue "
            f"{latest['reference_kwh']:.1f} kWh, écart {latest['residual_kwh']:+.1f} kWh."
        )
    if monitor["episodes"]:
        with st.expander("Historique récent des incidents"):
            for episode in reversed(monitor["episodes"][-5:]):
                if episode.get("ended_at") is None:
                    st.write(f"Actif depuis {episode['started_at']:%d/%m/%Y %H:%M} · {episode['hours']} h observées.")
                else:
                    st.write(f"{episode['started_at']:%d/%m/%Y %H:%M} – retour sous seuil {episode['ended_at']:%d/%m/%Y %H:%M} · {episode['hours']} h.")


def render_monitor_status(play, reference_rule=None, reference_error=None):
    monitor = play.monitor.snapshot() if play and play.monitor else ResidualMonitor.from_rule(reference_rule or {}).snapshot()
    label, tone = monitor_appearance(monitor["state"])
    badge = f'<span class="operator-status {tone}" role="status" aria-live="polite"><span aria-hidden="true">●</span>{label}'
    if tone == "active" and monitor.get("latest") and monitor.get("active_episode"):
        latest = monitor["latest"]
        episode = monitor["active_episode"]
        explanation = (
            f"Le {latest['timestamp']:%d/%m/%Y à %H:%M}, la consommation mesurée de "
            f"{latest['actual_kwh']:.1f} kWh dépasse la référence attendue de "
            f"{latest['reference_kwh']:.1f} kWh, soit un écart de {latest['residual_kwh']:+.1f} kWh. "
            f"L'écart dépasse le seuil calibré de {monitor['threshold_kwh']:.1f} kWh et persiste depuis "
            f"{episode['started_at']:%d/%m/%Y à %H:%M} ({episode['hours']} heures consécutives). "
            "Comparer les relevés et vérifier le compteur, puis contrôler les horaires et consignes CVC. "
            "Si l'écart persiste, solliciter le mainteneur. Cette surveillance ne permet pas de diagnostiquer "
            "un équipement et ne déclenche aucune action automatique."
        )
        badge += f'<details><summary>ⓘ Pourquoi ?</summary><div class="why"><p>{escape(explanation)}</p></div></details>'
    badge += "</span>"
    st.markdown(badge, unsafe_allow_html=True)
    if monitor["episodes"]:
        with st.expander("Historique récent"):
            for episode in reversed(monitor["episodes"][-5:]):
                if episode.get("ended_at") is None:
                    st.write(f"Actif depuis {episode['started_at']:%d/%m/%Y %H:%M} · {episode['hours']} h observées.")
                else:
                    st.write(f"{episode['started_at']:%d/%m/%Y %H:%M} – retour sous le seuil {episode['ended_at']:%d/%m/%Y %H:%M} · {episode['hours']} h.")


def render_replay_chart(frame, dates, path, play, model_error=None):
    st.subheader("Consommation · 24 dernières heures")
    if play and play.records:
        at = max(play.records)
        window = frame.loc[at - 23 * HOUR:at]
        chart = valid_energy(window).to_frame("actual_kwh")
        result = pd.DataFrame.from_dict(play.records, orient="index")
        chart.loc[result.index, "actual_kwh"] = result["actual_kwh"]
        chart["reference_kwh"] = result["reference_kwh"]
        simulated = any(t in play.injected_hours for t in chart.index)
        if simulated:
            st.caption("● La courbe de consommation inclut la surconsommation simulée.")
        draw_chart(chart, simulated=simulated)
    elif not len(dates):
        st.info("Aucune heure disponible après la période de calibration.")
    elif not path.is_file() or model_error:
        st.info(f"Référence attendue indisponible : {model_error or 'artefact local absent'}.")
    else:
        st.caption("Choisissez le début du rejeu puis cliquez sur Lancer.")



def replay_chart_data(frame, play, at, hours):
    """Historical values through cursor, overlaid by replay results where known."""
    start = pd.Timestamp(at) - (hours - 1) * HOUR
    window = frame.loc[(frame.index >= start) & (frame.index <= at)]
    chart = valid_energy(window).to_frame("actual_kwh")
    result = pd.DataFrame.from_dict(play.records, orient="index") if play.records else pd.DataFrame()
    if not result.empty:
        result = result.loc[(result.index >= start) & (result.index <= at)]
        chart = chart.reindex(chart.index.union(result.index)).sort_index()
        # Replayed values always win over source history, including HVAC additions.
        chart.loc[result.index, "actual_kwh"] = result["actual_kwh"]
        chart["reference_kwh"] = np.nan
        chart.loc[result.index, "reference_kwh"] = result["reference_kwh"]
    else:
        chart["reference_kwh"] = np.nan
    return chart


def render_replay_chart(frame, dates, path, play, model_error=None, window_label="24 h"):
    hours = CHART_WINDOWS[window_label]
    if play and play.records:
        at = max(play.records)
        chart = replay_chart_data(frame, play, at, hours)
        st.subheader(f"Consommation \u00b7 {window_label} jusqu'au {at:%d/%m/%Y %H:%M}")
        if any(t in play.injected_hours for t in chart.index):
            st.caption("Les heures simul\u00e9es d\u00e9j\u00e0 r\u00e9v\u00e9l\u00e9es sont incluses.")
        draw_chart(chart, simulated=any(t in play.injected_hours for t in chart.index))
    elif not len(dates):
        st.subheader(f"Consommation \u00b7 {window_label}")
        st.info("Aucune heure disponible apr\u00e8s la p\u00e9riode de calibration.")
    elif not path.is_file() or model_error:
        st.subheader(f"Consommation \u00b7 {window_label}")
        st.info(f"R\u00e9f\u00e9rence attendue indisponible : {model_error or 'artefact local absent'}.")
    else:
        st.subheader(f"Consommation \u00b7 {window_label}")
        st.caption("Choisissez le d\u00e9but du rejeu puis cliquez sur Lancer.")


def scenario_state():
    play = st.session_state.get("playback")
    pending = st.session_state.get("hvac_pending", False)
    active_replay = play is not None and not play.stopped and play.cursor <= play.end
    used = play is not None and play.scenario_start is not None
    scheduled = (
        active_replay and used and not play.scenario_stopped
        and play.cursor <= play.scenario_end
    )
    count = play.scenario_hours_played if used else 0
    if pending:
        status, tone = "Programmé · au démarrage", "queued"
    elif scheduled and play.paused:
        status, tone = f"En pause · {count}/{HVAC_DURATION_HOURS} h", "queued"
    elif scheduled and count == 0:
        status, tone = f"Programmé · {count}/{HVAC_DURATION_HOURS} h", "queued"
    elif scheduled:
        status, tone = f"Actif · {count}/{HVAC_DURATION_HOURS} h", "active"
    elif used and play.scenario_stopped:
        status, tone = f"Arrêté · {count}/{HVAC_DURATION_HOURS} h", "stopped"
    elif used and play.cursor > play.end and play.cursor <= play.scenario_end:
        status, tone = f"Fin du rejeu · {count}/{HVAC_DURATION_HOURS} h", "stopped"
    elif used:
        status, tone = f"Terminé · {count}/{HVAC_DURATION_HOURS} h", "done"
    else:
        status, tone = "Inactif", "ready"
    return play, pending, active_replay, used, scheduled, status, tone


def write_scenario_status(slot):
    *_, status, tone = scenario_state()
    increment = st.session_state.get("hvac_increment_kwh", DEFAULT_HVAC_INCREMENT_KWH)
    slot.markdown(
        f'<span class="hvac-chip {tone}"><span class="hvac-setting">Réglage +{increment} kWh/h</span>'
        f'<strong class="hvac-state">{status}</strong></span>',
        unsafe_allow_html=True,
    )

def scenario_panel():
    play, pending, active_replay, used, scheduled, _, _ = scenario_state()
    st.markdown(
        """<style>
        .hvac-label {font-size:.73rem;font-weight:750;letter-spacing:.11em;color:#82ceb8;}
        .hvac-chip {display:flex;align-items:center;justify-content:space-between;gap:.45rem;
            flex-wrap:wrap;margin:.25rem 0 .55rem;padding:.45rem .6rem;border-radius:.55rem;
            border:1px solid #50616a;font-size:.82rem;background:#233039;color:#d7e2e5;}
        .hvac-setting {color:#c2d0d5;}
        .hvac-state {font-weight:750;white-space:nowrap;}
        .hvac-chip.queued {border-color:#bd8235;background:#33291e;color:#ffce90;}
        .hvac-chip.active {border-color:#35b78e;background:#173a32;color:#a2f0d4;}
        .hvac-chip.stopped,.hvac-chip.done {border-color:#62717b;color:#d7e2e5;}
        </style>""", unsafe_allow_html=True,
    )
    with st.container(border=True):
        st.markdown('<span class="hvac-label">SCÉNARIO DE DÉMONSTRATION</span>', unsafe_allow_html=True)
        st.subheader("Surconsommation HVAC")
        increment = st.selectbox("Injection configuree (kWh/h)", list(range(1, 11)), index=7,
                                 format_func=lambda value: f"+{value} kWh / h",
                                 key="hvac_increment_kwh")
        status_slot = st.empty()
        write_scenario_status(status_slot)
        if scheduled and play is not None and not play.scenario_stopped:
            play.scenario_increment_kwh = increment
        st.caption("Ajout à la consommation électrique totale, simulé comme hypothèse CVC (pas un sous-compteur).")
        st.caption(f"Réglage : +{increment} kWh de consommation totale par heure injectée, jusqu’à 24 heures.")
        if st.button("Ajouter le scénario", type="primary", width="stretch",
                     disabled=pending or scheduled, key="add_hvac"):
            if active_replay:
                play.schedule_hvac(play.cursor, increment)
            else:
                st.session_state.hvac_pending = True
            st.rerun(scope="app")
        with st.popover("ⓘ Comment ça marche ?"):
            st.write(
                f"À chaque heure non encore rejouée, le scénario ajoute {increment} kWh à la consommation électrique totale, "
                "puis recalcule l’écart à la référence attendue. Le réglage s’applique dès l’heure suivante, "
                "sans modifier les heures déjà affichées ni redémarrer les 24 heures. Le scénario illustre une hausse "
                "hypothétique de type CVC : il ne mesure pas un équipement CVC dédié. "
                "Les relevés sources restent intacts et aucun équipement n’est commandé."
            )
        if st.button("Arrêter le scénario", key="stop_hvac", width="stretch",
                     disabled=not (pending or scheduled)):
            if scheduled:
                play.scenario_stopped = True
            st.session_state.hvac_pending = False
            st.rerun(scope="app")
    return status_slot
