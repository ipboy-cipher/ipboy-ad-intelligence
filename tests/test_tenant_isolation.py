from types import SimpleNamespace

import pandas as pd

from src.auth import load_campaign_rows, save_campaign_rows


class FakeQuery:
    def __init__(self, rows):
        self.rows = rows
        self.filters = []
        self.selected = None
        self.offset_range = None

    def select(self, columns):
        self.selected = columns
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        return self

    def order(self, column):
        return self

    def range(self, start, end):
        self.offset_range = (start, end)
        return self

    def execute(self):
        rows = [
            row for row in self.rows
            if all(row.get(column) == value for column, value in self.filters)
        ]
        if self.offset_range:
            start, end = self.offset_range
            rows = rows[start:end + 1]
        if self.selected:
            columns = [column.strip() for column in self.selected.split(",")]
            rows = [{column: row[column] for column in columns if column in row} for row in rows]
        return SimpleNamespace(data=rows)


class FakeTableClient:
    def __init__(self, rows):
        self.rows = rows
        self.queries = []

    def table(self, name):
        query = FakeQuery(self.rows)
        self.queries.append((name, query))
        return query


def test_load_campaign_rows_always_scopes_query_to_requested_org():
    rows = [
        {"organization_id": "org-a", "date": "2026-12-01", "campaign": "A", "spend": 1,
         "impressions": 10, "clicks": 1, "conversions": 0, "revenue": 0},
        {"organization_id": "org-b", "date": "2026-12-01", "campaign": "B", "spend": 99,
         "impressions": 90, "clicks": 9, "conversions": 1, "revenue": 100},
    ]
    client = FakeTableClient(rows)

    result = load_campaign_rows(client, "org-a")

    assert list(result["campaign"]) == ["A"]
    table_name, query = client.queries[0]
    assert table_name == "campaign_daily_metrics"
    assert ("organization_id", "org-a") in query.filters


def test_load_campaign_rows_returns_empty_frame_for_org_without_data():
    client = FakeTableClient([
        {"organization_id": "org-b", "date": "2026-12-01", "campaign": "B", "spend": 99,
         "impressions": 90, "clicks": 9, "conversions": 1, "revenue": 100},
    ])

    result = load_campaign_rows(client, "org-a")

    assert result.empty
    assert "organization_id" not in result.columns


class FakeRpc:
    def __init__(self, name, params, result):
        self.name = name
        self.params = params
        self.result = result

    def execute(self):
        return SimpleNamespace(data=self.result)


class FakeRpcClient:
    def __init__(self, user_id, result=2):
        self.auth = SimpleNamespace(get_session=lambda: SimpleNamespace(
            user=SimpleNamespace(id=user_id)
        ))
        self.calls = []
        self.result = result

    def rpc(self, name, params):
        self.calls.append((name, params))
        return FakeRpc(name, params, self.result)


def test_save_campaign_rows_uses_atomic_rpc_and_explicit_org_scope():
    client = FakeRpcClient("user-a", result=2)
    data = pd.DataFrame([{
        "date": "2026-12-01", "campaign": "Campanha A", "spend": 10,
        "impressions": 100, "clicks": 10, "conversions": 2, "revenue": 50,
    }])

    count = save_campaign_rows(client, "org-a", "user-a", data, "report.csv")

    assert count == 2
    name, params = client.calls[0]
    assert name == "import_campaign_metrics_idempotent"
    assert params["target_org"] == "org-a"
    assert params["target_source_filename"] == "report.csv"
    assert len(params["rows_payload"]) == 1


def test_save_campaign_rows_rejects_mismatched_session_before_rpc():
    client = FakeRpcClient("user-b")
    data = pd.DataFrame([{
        "date": "2026-12-01", "campaign": "Campanha A", "spend": 10,
        "impressions": 100, "clicks": 10, "conversions": 2, "revenue": 50,
    }])

    try:
        save_campaign_rows(client, "org-a", "user-a", data, "report.csv")
    except RuntimeError as exc:
        assert "sessão expirou" in str(exc)
    else:
        raise AssertionError("Expected a session mismatch to be rejected")
    assert client.calls == []
