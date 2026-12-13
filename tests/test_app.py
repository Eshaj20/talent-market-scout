from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_app_renders_and_validates_empty_request():
    app = AppTest.from_file(Path(__file__).parents[1] / "app.py").run(timeout=20)
    assert app.title[0].value.endswith("Talent Market Scout")

    app.button[0].click().run(timeout=20)
    assert any("both a role and a location" in error.value for error in app.error)
