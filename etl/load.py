
import pandas as pd
from sqlalchemy import text
from config import get_dw_connection


def load_dimension(df, table_name, unique_column):
    engine = get_dw_connection()

    with engine.begin() as connection:
        for _, row in df.iterrows():
            columns = list(df.columns)
            column_names = ", ".join(columns)
            placeholders = ", ".join([f":{col}" for col in columns])

            update_columns = [
                col for col in columns if col != unique_column
            ]

            update_statement = ", ".join([
                f"{col} = VALUES({col})" for col in update_columns
            ])

            query = text(f"""
                INSERT INTO {table_name} ({column_names})
                VALUES ({placeholders})
                ON DUPLICATE KEY UPDATE {update_statement}
            """)

            row_data = {
                key: None if pd.isna(value) else value
                for key, value in row.to_dict().items()
            }

            connection.execute(query, row_data)

    print(f"{table_name} berhasil di-load")


def load_dimensions(dimensions, dim_date):
    load_dimension(dimensions["DIM_EVENT"], "DIM_EVENT", "event_id")
    load_dimension(dimensions["DIM_FANDOM"], "DIM_FANDOM", "fandom_name")
    load_dimension(dimensions["DIM_CATEGORY"], "DIM_CATEGORY", "category_name")
    load_dimension(dimensions["DIM_PRODUCT"], "DIM_PRODUCT", "product_id")
    load_dimension(dim_date, "DIM_DATE", "date_key")


def prepare_survey_dimensions(dimensions, survey):
    extra_fandom = pd.DataFrame({
        "fandom_id": None,
        "fandom_name": survey["fandom_name"].dropna().unique()
    })

    dimensions["DIM_FANDOM"] = (
        pd.concat(
            [dimensions["DIM_FANDOM"], extra_fandom],
            ignore_index=True
        )
        .drop_duplicates(subset="fandom_name")
    )

    extra_category = pd.DataFrame({
        "category_id": None,
        "category_name": survey["category_name"].dropna().unique()
    })

    dimensions["DIM_CATEGORY"] = (
        pd.concat(
            [dimensions["DIM_CATEGORY"], extra_category],
            ignore_index=True
        )
        .drop_duplicates(subset="category_name")
    )

    return dimensions


def map_sales_keys(fact_sales):
    engine = get_dw_connection()

    dim_event = pd.read_sql(
        "SELECT event_key, event_id FROM DIM_EVENT", engine
    )

    dim_product = pd.read_sql(
        "SELECT product_key, product_id FROM DIM_PRODUCT", engine
    )

    fact = fact_sales.copy()
    fact = fact.merge(dim_event, on="event_id", how="left")
    fact = fact.merge(dim_product, on="product_id", how="left")

    return fact


def load_fact_sales(fact_sales):
    engine = get_dw_connection()

    columns = [
        "detail_id", "transaction_id", "date_key", "event_key",
        "product_key", "quantity_sold", "unit_price", "gross_sales",
        "discount", "net_sales", "unit_cost", "total_cost", "gross_profit"
    ]

    fact = fact_sales[columns].copy()

    query = text("""
        INSERT INTO FACT_SALES (
            detail_id, transaction_id, date_key, event_key, product_key,
            quantity_sold, unit_price, gross_sales, discount, net_sales,
            unit_cost, total_cost, gross_profit
        )
        VALUES (
            :detail_id, :transaction_id, :date_key, :event_key, :product_key,
            :quantity_sold, :unit_price, :gross_sales, :discount, :net_sales,
            :unit_cost, :total_cost, :gross_profit
        )
        ON DUPLICATE KEY UPDATE
            transaction_id = VALUES(transaction_id),
            date_key = VALUES(date_key),
            event_key = VALUES(event_key),
            product_key = VALUES(product_key),
            quantity_sold = VALUES(quantity_sold),
            unit_price = VALUES(unit_price),
            gross_sales = VALUES(gross_sales),
            discount = VALUES(discount),
            net_sales = VALUES(net_sales),
            unit_cost = VALUES(unit_cost),
            total_cost = VALUES(total_cost),
            gross_profit = VALUES(gross_profit)
    """)

    with engine.begin() as connection:
        for _, row in fact.iterrows():
            row_data = {
                key: None if pd.isna(value) else value
                for key, value in row.to_dict().items()
            }
            connection.execute(query, row_data)

    print("FACT_SALES berhasil di-load")


def map_inventory_keys(fact_inventory):
    engine = get_dw_connection()

    dim_event = pd.read_sql(
        "SELECT event_key, event_id FROM DIM_EVENT", engine
    )

    dim_product = pd.read_sql(
        "SELECT product_key, product_id FROM DIM_PRODUCT", engine
    )

    fact = fact_inventory.copy()
    fact = fact.merge(dim_event, on="event_id", how="left")
    fact = fact.merge(dim_product, on="product_id", how="left")

    return fact


def load_fact_inventory(fact_inventory):
    engine = get_dw_connection()

    columns = [
        "date_key", "event_key", "product_key", "initial_stock",
        "stock_in", "adjustment", "quantity_sold", "ending_stock"
    ]

    fact = fact_inventory[columns].copy()

    query = text("""
        INSERT INTO FACT_INVENTORY (
            date_key, event_key, product_key, initial_stock,
            stock_in, adjustment, quantity_sold, ending_stock
        )
        VALUES (
            :date_key, :event_key, :product_key, :initial_stock,
            :stock_in, :adjustment, :quantity_sold, :ending_stock
        )
        ON DUPLICATE KEY UPDATE
            initial_stock = VALUES(initial_stock),
            stock_in = VALUES(stock_in),
            adjustment = VALUES(adjustment),
            quantity_sold = VALUES(quantity_sold),
            ending_stock = VALUES(ending_stock)
    """)

    with engine.begin() as connection:
        for _, row in fact.iterrows():
            row_data = {
                key: None if pd.isna(value) else value
                for key, value in row.to_dict().items()
            }
            connection.execute(query, row_data)

    print("FACT_INVENTORY berhasil di-load")


def map_survey_keys(fact_survey):
    engine = get_dw_connection()

    dim_event = pd.read_sql(
        "SELECT event_key, event_name FROM DIM_EVENT", engine
    )

    dim_fandom = pd.read_sql(
        "SELECT fandom_key, fandom_name FROM DIM_FANDOM", engine
    )

    dim_category = pd.read_sql(
        "SELECT category_key, category_name FROM DIM_CATEGORY", engine
    )

    fact = fact_survey.copy()
    fact = fact.merge(dim_event, on="event_name", how="left")
    fact = fact.merge(dim_fandom, on="fandom_name", how="left")
    fact = fact.merge(dim_category, on="category_name", how="left")

    return fact


def load_fact_survey(fact_survey):
    engine = get_dw_connection()

    columns = [
        "source_response_id", "date_key", "event_key", "fandom_key",
        "category_key", "respondent_id", "interest_score"
    ]

    fact = fact_survey[columns].copy()

    query = text("""
        INSERT INTO FACT_SURVEY (
            source_response_id, date_key, event_key, fandom_key,
            category_key, respondent_id, interest_score
        )
        VALUES (
            :source_response_id, :date_key, :event_key, :fandom_key,
            :category_key, :respondent_id, :interest_score
        )
        ON DUPLICATE KEY UPDATE
            date_key = VALUES(date_key),
            event_key = VALUES(event_key),
            fandom_key = VALUES(fandom_key),
            category_key = VALUES(category_key),
            respondent_id = VALUES(respondent_id),
            interest_score = VALUES(interest_score)
    """)

    with engine.begin() as connection:
        for _, row in fact.iterrows():
            row_data = {
                key: None if pd.isna(value) else value
                for key, value in row.to_dict().items()
            }
            connection.execute(query, row_data)

    print("FACT_SURVEY berhasil di-load")


if __name__ == "__main__":
    from extract import extract_oltp, extract_survey
    from transform import (
        transform_dimensions,
        transform_date,
        transform_fact_sales,
        transform_fact_inventory,
        transform_fact_survey
    )

    print("\n========== EXTRACT ==========")
    data = extract_oltp()
    survey = extract_survey()

    print("\n========== TRANSFORM ==========")
    dimensions = transform_dimensions(data)
    dim_date = transform_date(data, survey)
    dimensions = prepare_survey_dimensions(dimensions, survey)

    fact_sales = transform_fact_sales(data)
    fact_inventory = transform_fact_inventory(data)
    fact_survey = transform_fact_survey(survey)

    print("\n========== LOAD DIMENSION ==========")
    load_dimensions(dimensions, dim_date)

    print("\n========== LOAD FACT SALES ==========")
    load_fact_sales(map_sales_keys(fact_sales))

    print("\n========== LOAD FACT INVENTORY ==========")
    load_fact_inventory(map_inventory_keys(fact_inventory))

    print("\n========== LOAD FACT SURVEY ==========")
    load_fact_survey(map_survey_keys(fact_survey))

    print("\n========== ETL SELESAI ==========")