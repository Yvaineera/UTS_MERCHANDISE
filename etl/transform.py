
import pandas as pd


def transform_dimensions(oltp_data):
    dim_event = oltp_data["EVENT"].copy()
    dim_fandom = oltp_data["FANDOM"].copy()
    dim_category = oltp_data["CATEGORY"].copy()

    dim_product = (
        oltp_data["PRODUCT"]
        .merge(oltp_data["FANDOM"], on="fandom_id")
        .merge(oltp_data["CATEGORY"], on="category_id")
    )

    dim_product = dim_product[[
        "product_id",
        "product_name",
        "fandom_name",
        "category_name",
        "cost_price",
        "selling_price"
    ]]

    return {
        "DIM_EVENT": dim_event,
        "DIM_FANDOM": dim_fandom,
        "DIM_CATEGORY": dim_category,
        "DIM_PRODUCT": dim_product
    }


def transform_date(oltp_data, survey=None):
    dates = []

    for _, event in oltp_data["EVENT"].iterrows():
        dates.extend([event["start_date"], event["end_date"]])

    transaction_dates = pd.to_datetime(
        oltp_data["SALES_TRANSACTION"]["transaction_time"]
    ).dt.normalize()

    dates.extend(transaction_dates.tolist())

    if survey is not None:
        survey_dates = pd.to_datetime(
            survey["survey_date"]
        ).dt.normalize()

        dates.extend(survey_dates.tolist())

    date_series = (
        pd.to_datetime(pd.Series(dates))
        .dropna()
        .dt.normalize()
        .drop_duplicates()
        .sort_values()
    )

    dim_date = pd.DataFrame({"full_date": date_series})

    dim_date["date_key"] = (
        dim_date["full_date"].dt.strftime("%Y%m%d").astype(int)
    )
    dim_date["day"] = dim_date["full_date"].dt.day
    dim_date["month"] = dim_date["full_date"].dt.month
    dim_date["year"] = dim_date["full_date"].dt.year

    return dim_date[[
        "date_key", "full_date", "day", "month", "year"
    ]]


def transform_fact_sales(oltp_data):
    sales = oltp_data["SALES_TRANSACTION"].copy()
    details = oltp_data["TRANSACTION_DETAIL"].copy()
    products = oltp_data["PRODUCT"].copy()

    sales = sales[
        sales["transaction_status"] == "COMPLETED"
    ]

    fact = details.merge(
        sales,
        on="transaction_id",
        how="inner"
    )

    fact = fact.merge(
        products[["product_id", "cost_price"]],
        on="product_id",
        how="left"
    )

    transaction_date = pd.to_datetime(fact["transaction_time"])
    fact["date_key"] = transaction_date.dt.strftime("%Y%m%d").astype(int)

    fact["gross_sales"] = fact["quantity"] * fact["unit_price"]
    fact["discount"] = fact["discount"].fillna(0)
    fact["net_sales"] = fact["gross_sales"] - fact["discount"]

    fact["unit_cost"] = fact["cost_price"]
    fact["total_cost"] = fact["quantity"] * fact["unit_cost"]
    fact["gross_profit"] = fact["net_sales"] - fact["total_cost"]

    fact = fact.rename(columns={"quantity": "quantity_sold"})

    return fact[[
        "detail_id",
        "transaction_id",
        "date_key",
        "event_id",
        "product_id",
        "quantity_sold",
        "unit_price",
        "gross_sales",
        "discount",
        "net_sales",
        "unit_cost",
        "total_cost",
        "gross_profit"
    ]]


def transform_fact_inventory(oltp_data):
    stock = oltp_data["STOCK_MOVEMENT"].copy()
    sales = oltp_data["SALES_TRANSACTION"].copy()
    details = oltp_data["TRANSACTION_DETAIL"].copy()
    events = oltp_data["EVENT"].copy()

    initial = (
        stock[stock["movement_type"] == "INITIAL"]
        .groupby(["event_id", "product_id"])["quantity"]
        .sum()
        .reset_index(name="initial_stock")
    )

    stock_in = (
        stock[stock["movement_type"] == "IN"]
        .groupby(["event_id", "product_id"])["quantity"]
        .sum()
        .reset_index(name="stock_in")
    )

    adjustment = (
        stock[stock["movement_type"] == "ADJUSTMENT"]
        .groupby(["event_id", "product_id"])["quantity"]
        .sum()
        .reset_index(name="adjustment")
    )

    completed_sales = sales[
        sales["transaction_status"] == "COMPLETED"
    ]

    sales_detail = details.merge(
        completed_sales[["transaction_id", "event_id"]],
        on="transaction_id",
        how="inner"
    )

    quantity_sold = (
        sales_detail
        .groupby(["event_id", "product_id"])["quantity"]
        .sum()
        .reset_index(name="quantity_sold")
    )

    fact = stock[["event_id", "product_id"]].drop_duplicates()

    for df in [initial, stock_in, adjustment, quantity_sold]:
        fact = fact.merge(
            df,
            on=["event_id", "product_id"],
            how="left"
        )

    columns = [
        "initial_stock",
        "stock_in",
        "adjustment",
        "quantity_sold"
    ]

    fact[columns] = fact[columns].fillna(0)

    fact = fact.merge(
        events[["event_id", "end_date"]],
        on="event_id",
        how="left"
    )

    fact["date_key"] = (
        pd.to_datetime(fact["end_date"])
        .dt.strftime("%Y%m%d")
        .astype(int)
    )

    fact["ending_stock"] = (
        fact["initial_stock"]
        + fact["stock_in"]
        + fact["adjustment"]
        - fact["quantity_sold"]
    )

    return fact[[
        "date_key",
        "event_id",
        "product_id",
        "initial_stock",
        "stock_in",
        "adjustment",
        "quantity_sold",
        "ending_stock"
    ]]


def transform_fact_survey(survey):
    fact = survey.copy()

    fact["source_response_id"] = range(1, len(fact) + 1)

    survey_date = pd.to_datetime(fact["survey_date"])
    fact["date_key"] = survey_date.dt.strftime("%Y%m%d").astype(int)

    return fact[[
        "source_response_id",
        "date_key",
        "event_name",
        "fandom_name",
        "category_name",
        "respondent_id",
        "interest_score"
    ]]