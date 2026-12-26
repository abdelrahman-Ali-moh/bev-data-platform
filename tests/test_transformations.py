import pytest
from pyspark.sql import SparkSession

from transformations import NUMERIC, to_typed, valid_rule

COLS = ["invoice_id", "ordered_on", "store_no", "item_no",
        "store_city", "county_name", "category_name", *NUMERIC]


@pytest.fixture(scope="session")
def spark():
    return SparkSession.builder.master("local[1]").getOrCreate()


def make(spark, *rows):
    base = dict.fromkeys(COLS, "1")
    base.update(invoice_id="A1", ordered_on="2026-01-15", store_city=" ames ")
    data = [tuple({**base, **r}[c] for c in COLS) for r in rows]
    return spark.createDataFrame(data, ", ".join(f"{c} string" for c in COLS))


def test_exact_duplicates_removed(spark):
    assert to_typed(make(spark, {}, {}, {"item_no": "2"})).count() == 2


def test_parsing_and_cleaning(spark):
    row = to_typed(make(spark, {"sales_dollars": "$-1,234.50",
                                "ordered_on": "01/15/2026"})).first()
    assert float(row.sales_dollars) == -1234.50
    assert str(row.order_date) == "2026-01-15"
    assert row.store_city == "AMES"
    assert row.is_return


@pytest.mark.parametrize("change, expected", [
    ({}, 1), ({"ordered_on": "2025-12-31"}, 0),
    ({"sales_dollars": "abc"}, 0), ({"invoice_id": None}, 0),
])
def test_valid_rule(spark, change, expected):
    assert to_typed(make(spark, change)).filter(valid_rule(2026)).count() == expected