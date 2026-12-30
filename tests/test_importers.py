from moneylanes.importers import import_csv_text


def test_import_generic_csv() -> None:
    raw = "\n".join(
        [
            "date,from,to,amount,currency,to_amount,to_currency,note",
            "2030-01-05,Income:Salary,North:Checking,3400,EUR,,,Monthly pay",
            "2030-01-10,North:Checking,Cash:USD,90,EUR,100,USD,Exchange",
            "2030-01-12,North:Checking,Expense:Rent,950,EUR,,,Rent",
        ]
    )
    doc = import_csv_text(raw, title="CSV Demo", rates={"USD": 0.9})
    assert doc["title"] == "CSV Demo"
    assert len(doc["scenarios"][0]["transfers"]) == 3
    kinds = {a["id"]: a["kind"] for a in doc["accounts"]}
    assert kinds["income_salary"] == "income"
    assert kinds["expense_rent"] == "expense"
    assert kinds["north_checking"] == "asset"
    assert doc["scenarios"][0]["transfers"][1]["to_amount"] == 100.0
