from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from datetime import date


@pytest.mark.parametrize("page", sorted(Path("pages").glob("*.py")))
def test_view(page: Path) -> None:
    at = AppTest.from_file("app.py", default_timeout=20).run()
    if not page.name.startswith("01"):
        at.switch_page(str(page)).run()
    assert not at.error and not at.exception
    assert page.stem[3:].replace("_", " ") in str(
        [h.proto.body for h in at.get("html")]
    )
    at.selectbox(key="city").select("Pune")
    at.selectbox(key="model").select("Tata Ace EV")
    at.date_input[0].set_value((date(2026, 11, 30), date(2026, 11, 30)))
    at.run()
    assert not at.error and not at.exception
    assert not at.session_state.context[0].empty
    at.selectbox(key="status").select("Service").run()
    assert at.info and "No vehicles" in at.info[0].value
    assert not at.error and not at.exception
