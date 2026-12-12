import json

import streamlit as st

from dashboard.data import ROOT, load_dashboard_data
from dashboard.operator import render_operator


st.set_page_config(
    page_title="Jumeau énergétique",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(ttl=60)
def cached_dashboard_data(config_path):
    return load_dashboard_data(config_path)


def main():
    try:
        data = cached_dashboard_data(ROOT / "config.json")
    except FileNotFoundError as error:
        st.title("Jumeau énergétique")
        st.info(
            "Les exports ne sont pas encore disponibles. Récupérez les données "
            "sources puis exécutez `python -m twin prepare` depuis la racine du projet."
        )
        st.caption(str(error))
        return
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        st.error(f"Impossible de charger les exports : {error}")
        return

    render_operator(data, data.metadata["building"]["building_id"], ROOT)


if __name__ == "__main__":
    main()
