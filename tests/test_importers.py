import pytest

from moneylanes.importers import import_csv_text, import_hledger_csv_text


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


def test_import_hledger_csv_two_postings() -> None:
    raw = "\n".join(
        [
            "txnidx,date,date2,status,code,description,comment,account,amount,commodity,credit,debit,posting-status,posting-comment",
            "1,2030-01-05,,,,Salary,,Income:Salary,-2900,EUR,,,,",
            "1,2030-01-05,,,,Salary,,Assets:North:Checking,2900,EUR,,,,",
            "2,2030-01-10,,,,Exchange,,Assets:North:Checking,-90,EUR,,,,",
            "2,2030-01-10,,,,Exchange,,Assets:Cash:Wallet,100,USD,,,,",
        ]
    )
    doc = import_hledger_csv_text(raw, base_currency="EUR", rates={"USD": 0.9})
    txs = doc["scenarios"][0]["transfers"]
    assert len(txs) == 2
    assert txs[0]["amount"] == 2900.0
    assert txs[1]["to_amount"] == 100.0


def test_import_hledger_rejects_split_transaction() -> None:
    raw = "\n".join(
        [
            "txnidx,date,account,amount,commodity,description",
            "7,2030-01-05,Income:Salary,-1000,EUR,Split",
            "7,2030-01-05,Assets:Checking,700,EUR,Split",
            "7,2030-01-05,Expenses:Tax,300,EUR,Split",
        ]
    )
    with pytest.raises(ValueError, match="#7.*3 postings"):
        import_hledger_csv_text(raw)
