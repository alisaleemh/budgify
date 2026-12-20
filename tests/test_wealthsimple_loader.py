from transaction_tracker.loaders.wealthsimple import (
    WealthsimpleLoader,
    normalize_statement_filename,
)


def test_normalize_statement_filename():
    assert normalize_statement_filename(
        "credit-card-statement-transactions-2026-05-01.csv"
    ) == "ws-05-2026.csv"
    assert normalize_statement_filename("ws-05-2026.csv") == "ws-05-2026.csv"


def test_wealthsimple_loader_parses_sample(tmp_path):
    sample = tmp_path / "credit-card-statement-transactions-2026-05-01.csv"
    sample.write_text(
        "\n".join(
            [
                "transaction_date,post_date,type,details,amount,currency",
                "2026-05-04,2026-05-04,Purchase,DAATA GRILL,15.81,CAD",
                "2026-05-17,2026-05-17,Refund settled,UBER CANADA,-22.14,CAD",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    txs = list(WealthsimpleLoader().load(str(sample)))

    assert len(txs) == 2
    assert [tx.date.isoformat() for tx in txs] == ["2026-05-04", "2026-05-17"]
    assert [tx.description for tx in txs] == ["Purchase", "Refund"]
    assert [tx.merchant for tx in txs] == ["DAATA GRILL", "UBER CANADA"]
    assert [tx.amount for tx in txs] == [15.81, -22.14]


def test_transaction_history_matches_statement(tmp_path):
    from transaction_tracker.cli import _detect_loader_name

    old = tmp_path / "ws-05-2026.csv"
    new = tmp_path / "ws-ytd.csv"
    old.write_text(
        "transaction_date,post_date,type,details,amount,currency\n"
        "2026-05-04,2026-05-04,Purchase,Example Store,15.81,CAD\n"
        "2026-05-17,2026-05-17,Refund initiated,Example Store,-22.14,CAD\n"
        "2026-05-17,2026-05-17,Refund settled,Example Store,22.14,CAD\n"
        "2026-05-17,2026-05-17,Refund settled,Example Store,-22.14,CAD\n"
        "2026-05-20,2026-05-20,Payment,Payment,-100,CAD\n"
    )
    new.write_text(
        "transaction_date,account_name,transaction_type,status,merchant,amount,currency,notes,category,tags\n"
        "2026-05-04,Credit Card,Purchase,Pending,Example Store,-15.81,CAD,,Shopping\n"
        "2026-05-17,Credit Card,Refund,Posted,example  store,22.14,CAD,,,\n"
        "2026-05-20,Credit Card,Payment,Posted,Payment,100,CAD,,,\n"
    )
    assert _detect_loader_name(new.name, {"wealthsimple": ""}) == "wealthsimple"
    for include_payments in (False, True):
        assert list(WealthsimpleLoader().load(old, include_payments)) == list(
            WealthsimpleLoader().load(new, include_payments)
        )
