from pyspark.sql import DataFrame, functions as F

NUMERIC = {
    "pack": "int", "bottle_volume_ml": "int",
    "state_bottle_cost": "decimal(12,2)", "state_bottle_retail": "decimal(12,2)",
    "sales_bottles": "int", "sales_dollars": "decimal(14,2)",
    "sales_liters": "decimal(14,2)", "sales_gallons": "decimal(14,2)",
}


def to_typed(df: DataFrame) -> DataFrame:
    cols = [c for c in df.columns if c not in ("ingested_at", "source_file")]
    out = df.dropDuplicates(cols).withColumn("order_date", F.expr(
        "coalesce(try_cast(ordered_on AS date), "
        "cast(try_to_timestamp(ordered_on, 'MM/dd/yyyy') AS date))"))
    for c, t in NUMERIC.items():
        out = out.withColumn(c, F.expr(f"try_cast(regexp_replace({c}, '[$,]', '') AS {t})"))
    for c in ["store_city", "county_name", "category_name"]:
        out = out.withColumn(c, F.upper(F.trim(c)))
    return out.withColumn("is_return", F.col("sales_dollars") < 0)


def valid_rule(year: int):
    return F.coalesce(F.expr(f"""invoice_id IS NOT NULL AND store_no IS NOT NULL
        AND item_no IS NOT NULL AND sales_bottles IS NOT NULL
        AND sales_dollars IS NOT NULL AND year(order_date) = {year}"""), F.lit(False))
