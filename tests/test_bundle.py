from moneylanes.bundle import render_standalone_html, serialize_view_model
from moneylanes.flows import parse_flows
from moneylanes.layout import build_view_model


def test_bundle_escapes_script_close_and_has_no_external_resources() -> None:
    doc = parse_flows(
        {
            "title": "Demo </script><script>alert(1)",
            "subtitle": "Sub",
            "locale": "en",
            "start": "2030-01-01",
            "end": "2030-01-31",
            "currencies": {"EUR": {"symbol": "€", "position": "suffix"}},
            "sizing": {"base": "EUR", "rates": {}},
            "groups": [{"id": "g", "label": "Bank"}],
            "accounts": [
                {"id": "inc", "label": "Pay", "group": "g", "currency": "EUR", "kind": "income"},
                {"id": "chk", "label": "Main", "group": "g", "currency": "EUR", "kind": "asset"},
            ],
            "opening": {"chk": 100},
            "periods": "monthly",
            "max_columns": 5,
            "kpis": [],
            "scenarios": [
                {
                    "id": "s1",
                    "label": "Base",
                    "transfers": [
                        {
                            "date": "2030-01-05",
                            "from": "inc",
                            "to": "chk",
                            "amount": 500,
                            "note": "</script>",
                        }
                    ],
                }
            ],
        }
    )
    view = build_view_model(doc)
    serialized = serialize_view_model(view)
    assert "</script" not in serialized.lower()
    assert "<\\/script" in serialized.lower()

    html = render_standalone_html(view)
    assert "window.MONEYLANES_VIEW =" in html
    assert "http://" not in html
    assert "https://" not in html
    assert "<script src=" not in html
    assert "</script><script>alert(1)" not in html
