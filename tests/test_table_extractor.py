import pytest
from decimal import Decimal
from pdf_extracter.table_extractor import (
    _map_header_columns,
    parse_line_items,
    LineItem,
    TableResult,
)


class TestHeaderMapping:
    def test_standard_headers(self):
        h = ["Sr No", "Description", "HSN", "Qty", "Rate", "Amount"]
        m = _map_header_columns(h)
        assert m["description"] == 1
        assert m["hsn"] == 2
        assert m["quantity"] == 3
        assert m["rate"] == 4
        assert m["amount"] == 5

    def test_varied_headers(self):
        h = ["#", "Particulars", "SAC", "Nos", "Unit", "Price", "Total"]
        m = _map_header_columns(h)
        assert m["description"] == 1
        assert m["hsn"] == 2
        assert m["quantity"] == 3
        assert m["unit"] == 4
        assert m["rate"] == 5
        assert m["amount"] == 6

    def test_empty_headers(self):
        m = _map_header_columns([])
        assert m == {}

    def test_no_match(self):
        m = _map_header_columns(["A", "B", "C"])
        assert m == {}


class TestParseLineItems:
    def test_simple_table(self):
        tables = [[
            ["#", "Description", "Qty", "Rate", "Amount"],
            ["1", "Steel Rods", "10", "500", "5000"],
            ["2", "Cement Bags", "20", "350", "7000"],
        ]]
        result = parse_line_items(tables)
        assert result.item_count == 2
        assert result.items[0].description == "Steel Rods"
        assert result.items[0].quantity == Decimal("10")
        assert result.items[0].rate == Decimal("500")
        assert result.items[0].amount == Decimal("5000")
        assert result.items[1].description == "Cement Bags"

    def test_totals_detected(self):
        tables = [[
            ["Item", "Amount"],
            ["Product A", "1000"],
            ["Product B", "2000"],
            ["Total", "3000"],
        ]]
        result = parse_line_items(tables)
        assert result.item_count == 2
        assert result.total == Decimal("3000")

    def test_table_count(self):
        result = parse_line_items([])
        assert result.table_count == 0
        assert result.item_count == 0

    def test_empty_rows_skipped(self):
        tables = [[
            ["Description", "Amount"],
            [],
            ["Item", "500"],
        ]]
        result = parse_line_items(tables)
        assert result.item_count == 1

    def test_to_dict(self):
        result = TableResult(
            items=[LineItem(description="Test", amount=Decimal("100"))],
            total=Decimal("100"),
        )
        d = result.to_dict()
        assert d["item_count"] == 1
        assert d["total"] == 100.0
        assert d["items"][0]["description"] == "Test"

    def test_line_item_to_dict(self):
        item = LineItem(
            description="Widget",
            hsn="1234",
            quantity=Decimal("5"),
            unit="pcs",
            rate=Decimal("100"),
            amount=Decimal("500"),
        )
        d = item.to_dict()
        assert d["description"] == "Widget"
        assert d["amount"] == 500.0
