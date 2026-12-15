
import os
from pathlib import Path

import subprocess
import sys
import pandas as pd
import streamlit as st
import plotly.express as px
from sqlalchemy import create_engine
from dotenv import load_dotenv


# ==================================================
# KONFIGURASI
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
ETL_DIR = BASE_DIR / "etl"
ETL_SCRIPT = ETL_DIR / "load.py"

st.set_page_config(
    page_title="Merchandise BI Dashboard",
    layout="wide"
)

st.markdown("""
<style>
.stButton > button {
    background-color: #2563EB !important;
    color: white !important;
    border: none !important;
    border-radius: 8px;
}

.stButton > button:hover {
    background-color: #1D4ED8 !important;
    color: white !important;
}

.stButton > button:active {
    background-color: #1E40AF !important;
}
</style>
""", unsafe_allow_html=True)

# Asumsi kategori minat tinggi pada skala 1-5
BATAS_MINAT_TINGGI = 4.0


# ==================================================
# KONEKSI DATABASE
# ==================================================

@st.cache_resource
def get_connection():
    host = os.getenv("DB_HOST")
    port = os.getenv("DB_PORT")
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")
    database = os.getenv("DW_DATABASE")

    url = (
        f"mysql+pymysql://{user}:{password}"
        f"@{host}:{port}/{database}"
    )

    return create_engine(url)


# ==================================================
# MENGAMBIL DATA WAREHOUSE
# ==================================================

@st.cache_data
def load_data():
    engine = get_connection()

    sales = pd.read_sql("""
        SELECT
            fs.*,
            dp.product_name,
            dp.fandom_name,
            dp.category_name,
            de.event_name,
            de.city
        FROM FACT_SALES fs
        JOIN DIM_PRODUCT dp
            ON fs.product_key = dp.product_key
        JOIN DIM_EVENT de
            ON fs.event_key = de.event_key
    """, engine)

    inventory = pd.read_sql("""
        SELECT
            fi.*,
            dp.product_name,
            dp.fandom_name,
            dp.category_name,
            de.event_name,
            de.city
        FROM FACT_INVENTORY fi
        JOIN DIM_PRODUCT dp
            ON fi.product_key = dp.product_key
        JOIN DIM_EVENT de
            ON fi.event_key = de.event_key
    """, engine)

    survey = pd.read_sql("""
        SELECT
            fs.*,
            df.fandom_name,
            dc.category_name,
            de.event_name
        FROM FACT_SURVEY fs
        JOIN DIM_FANDOM df
            ON fs.fandom_key = df.fandom_key
        JOIN DIM_CATEGORY dc
            ON fs.category_key = dc.category_key
        JOIN DIM_EVENT de
            ON fs.event_key = de.event_key
    """, engine)

    return sales, inventory, survey


sales_data, inventory_data, survey_data = load_data()


# ==================================================
# SIDEBAR DAN FILTER
# ==================================================

st.sidebar.title("Merchandise BI")
st.sidebar.caption("Business Intelligence Dashboard")

page = st.sidebar.radio(
    "Navigasi",
    [
        "Overview",
        "Analisis Penjualan",
        "Analisis Persediaan",
        "Preferensi Fandom",
        "Sumber Data & ETL"
    ]
)

all_events = sorted(set(
    sales_data["event_name"].dropna().tolist()
    + inventory_data["event_name"].dropna().tolist()
    + survey_data["event_name"].dropna().tolist()
))

selected_event = st.sidebar.selectbox(
    "Filter Event",
    ["Semua Event"] + all_events
)


# ==================================================
# FILTER DATA
# ==================================================

sales = sales_data.copy()
inventory = inventory_data.copy()
survey = survey_data.copy()

if selected_event != "Semua Event":
    sales = sales[sales["event_name"] == selected_event]
    inventory = inventory[inventory["event_name"] == selected_event]
    survey = survey[survey["event_name"] == selected_event]


# ==================================================
# HEADER
# ==================================================

st.title("📊 Merchandise BI Dashboard")
st.caption(
    "Analisis Penjualan, Persediaan, dan Preferensi Fandom "
    "pada Bisnis Merchandise Event Jejepangan"
)

if selected_event != "Semua Event":
    st.caption(f"Menampilkan data untuk: **{selected_event}**")
else:
    st.caption("Menampilkan data seluruh event.")


# ==================================================
# HALAMAN OVERVIEW
# ==================================================

if page == "Overview":

    st.subheader("Ringkasan Bisnis")

    total_sales = sales["net_sales"].sum()
    total_profit = sales["gross_profit"].sum()
    total_sold = sales["quantity_sold"].sum()
    total_stock = inventory["ending_stock"].sum()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Penjualan Bersih",
        f"Rp {total_sales:,.0f}"
    )

    col2.metric(
        "Laba Kotor",
        f"Rp {total_profit:,.0f}"
    )

    col3.metric(
        "Jumlah Produk Terjual",
        f"{total_sold:,.0f} unit"
    )

    col4.metric(
        "Total Stok Akhir",
        f"{total_stock:,.0f} unit"
    )

    st.divider()

    st.subheader("Evaluasi KPI")

    if not sales.empty:
        top_product = (
            sales.groupby("product_name")["quantity_sold"]
            .sum()
            .sort_values(ascending=False)
        )
        top_product_name = top_product.index[0]
        top_product_quantity = top_product.iloc[0]
    else:
        top_product_name = "-"
        top_product_quantity = 0

    if not survey.empty:
        average_interest = survey["interest_score"].mean()

        top_fandom = (
            survey.groupby("fandom_name")["interest_score"]
            .mean()
            .sort_values(ascending=False)
        )

        top_fandom_name = top_fandom.index[0]
        top_fandom_score = top_fandom.iloc[0]

    else:
        average_interest = 0
        top_fandom_name = "-"
        top_fandom_score = 0

    negative_stock = (
        (inventory["ending_stock"] < 0).any()
        if not inventory.empty else False
    )

    kpi_data = pd.DataFrame([
        {
            "Indikator KPI": "Total penjualan bersih",
            "Hasil Aktual": f"Rp {total_sales:,.0f}",
            "Target/Kriteria": "Dievaluasi berdasarkan perbandingan penjualan antar-event",
            "Hasil Evaluasi": "Tersedia" if not sales.empty else "Tidak ada data"
        },
        {
            "Indikator KPI": "Produk terjual",
            "Hasil Aktual": f"{top_product_name} ({top_product_quantity:,.0f} unit)",
            "Target/Kriteria": "Mengidentifikasi produk dengan penjualan tertinggi",
            "Hasil Evaluasi": "Teridentifikasi" if not sales.empty else "Tidak ada data"
        },
        {
            "Indikator KPI": "Laba kotor",
            "Hasil Aktual": f"Rp {total_profit:,.0f}",
            "Target/Kriteria": "Laba kotor bernilai positif",
            "Hasil Evaluasi": (
                "Tercapai" if total_profit > 0 else "Belum tercapai"
            ) if not sales.empty else "Tidak ada data"
        },
        {
            "Indikator KPI": "Stok akhir",
            "Hasil Aktual": f"{total_stock:,.0f} unit",
            "Target/Kriteria": "Tidak terdapat stok akhir negatif",
            "Hasil Evaluasi": (
                "Tercapai" if not negative_stock else "Perlu diperiksa"
            ) if not inventory.empty else "Tidak ada data"
        },
        {
            "Indikator KPI": "Preferensi fandom",
            "Hasil Aktual": (
                f"{top_fandom_name} ({top_fandom_score:.2f}/5)"
            ),
            "Target/Kriteria": f"Minat tinggi jika skor minimal {BATAS_MINAT_TINGGI:.1f}/5",
            "Hasil Evaluasi": (
                "Minat tinggi" if top_fandom_score >= BATAS_MINAT_TINGGI
                else "Belum mencapai kriteria"
            ) if not survey.empty else "Tidak ada data"
        }
    ])

    st.dataframe(kpi_data, use_container_width=True, hide_index=True)

    st.caption(
        "Catatan: Kriteria evaluasi merupakan asumsi untuk simulasi. "
        "Target nominal penjualan belum ditentukan oleh bisnis."
    )

    st.divider()

    st.subheader("Perbandingan Penjualan Antar-Event")

    if not sales.empty:
        event_sales = (
            sales.groupby("event_name", as_index=False)["net_sales"]
            .sum()
            .sort_values("net_sales", ascending=False)
        )

        fig = px.bar(
            event_sales,
            x="event_name",
            y="net_sales",
            title="Total Penjualan Bersih Berdasarkan Event",
            labels={
                "event_name": "Event",
                "net_sales": "Penjualan Bersih (Rp)"
            }
        )

        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Tidak ada data penjualan untuk ditampilkan.")

    if not survey.empty:

        col1, col2 = st.columns(2)

        col1.metric(
            "Rata-rata Skor Minat Responden",
            f"{average_interest:.2f} / 5"
        )

        col2.metric(
            "Fandom dengan Minat Tertinggi",
            f"{top_fandom_score:.2f} / 5",
            top_fandom_name
        )


# ==================================================
# HALAMAN ANALISIS PENJUALAN
# ==================================================

elif page == "Analisis Penjualan":

    st.subheader("Analisis Penjualan")

    if sales.empty:
        st.info("Tidak ada data penjualan.")
    else:
        col1, col2 = st.columns(2)

        product_sales = (
            sales.groupby("product_name", as_index=False)
            .agg(
                jumlah_terjual=("quantity_sold", "sum")
            )
            .sort_values("jumlah_terjual", ascending=False)
        )

        fig1 = px.bar(
            product_sales,
            x="product_name",
            y="jumlah_terjual",
            title="Produk Terlaris",
            labels={
                "product_name": "Produk",
                "jumlah_terjual": "Jumlah Terjual"
            }
        )

        col1.plotly_chart(fig1, use_container_width=True)

        fandom_sales = (
            sales.groupby("fandom_name", as_index=False)
            .agg(total_penjualan=("net_sales", "sum"))
            .sort_values("total_penjualan", ascending=False)
        )

        fig2 = px.pie(
            fandom_sales,
            names="fandom_name",
            values="total_penjualan",
            title="Kontribusi Penjualan per Fandom"
        )

        col2.plotly_chart(fig2, use_container_width=True)

        st.subheader("Detail Penjualan Produk")

        product_detail = (
            sales.groupby(
                ["product_name", "fandom_name", "category_name"],
                as_index=False
            )
            .agg(
                jumlah_terjual=("quantity_sold", "sum"),
                total_penjualan=("net_sales", "sum"),
                total_keuntungan=("gross_profit", "sum")
            )
            .sort_values("total_penjualan", ascending=False)
        )

        st.dataframe(
            product_detail,
            use_container_width=True,
            hide_index=True
        )


# ==================================================
# HALAMAN ANALISIS PERSEDIAAN
# ==================================================

elif page == "Analisis Persediaan":

    st.subheader("Analisis Persediaan")

    if inventory.empty:
        st.info("Tidak ada data persediaan.")
    else:
        col1, col2 = st.columns(2)

        col1.metric(
            "Total Stok Awal",
            f"{inventory['initial_stock'].sum():,.0f} unit"
        )

        col2.metric(
            "Total Stok Akhir",
            f"{inventory['ending_stock'].sum():,.0f} unit"
        )

        stock_product = (
            inventory.groupby("product_name", as_index=False)
            .agg(
                stok_awal=("initial_stock", "sum"),
                stok_masuk=("stock_in", "sum"),
                penyesuaian=("adjustment", "sum"),
                terjual=("quantity_sold", "sum"),
                stok_akhir=("ending_stock", "sum")
            )
        )

        fig = px.bar(
            stock_product,
            x="product_name",
            y=["stok_awal", "stok_masuk", "terjual", "stok_akhir"],
            barmode="group",
            title="Perbandingan Persediaan Produk",
            labels={
                "product_name": "Produk",
                "value": "Jumlah Unit",
                "variable": "Jenis Persediaan"
            }
        )

        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Detail Persediaan")

        st.dataframe(
            stock_product,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "Kriteria evaluasi: stok akhir tidak boleh bernilai negatif. "
            "Tidak digunakan batas stok minimum karena belum ditentukan "
            "dalam kebutuhan bisnis."
        )

        negative_stock_data = stock_product[
            stock_product["stok_akhir"] < 0
        ]

        if not negative_stock_data.empty:
            st.warning("Terdapat produk dengan stok akhir negatif.")
            st.dataframe(
                negative_stock_data,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.success("Tidak terdapat stok akhir negatif.")


# ==================================================
# HALAMAN PREFERENSI FANDOM
# ==================================================

elif page == "Preferensi Fandom":

    st.subheader("Analisis Preferensi Fandom")

    if survey.empty:
        st.info("Tidak ada data survei.")
    else:
        col1, col2 = st.columns(2)

        average_interest = survey["interest_score"].mean()

        col1.metric(
            "Rata-rata Skor Minat",
            f"{average_interest:.2f} / 5"
        )

        col2.metric(
            "Jumlah Responden",
            f"{survey['respondent_id'].nunique()}"
        )

        fandom_interest = (
            survey.groupby("fandom_name", as_index=False)
            .agg(
                rata_rata_minat=("interest_score", "mean"),
                jumlah_responden=("respondent_id", "nunique")
            )
            .sort_values("rata_rata_minat", ascending=False)
        )

        category_interest = (
            survey.groupby("category_name", as_index=False)
            .agg(
                rata_rata_minat=("interest_score", "mean")
            )
            .sort_values("rata_rata_minat", ascending=False)
        )

        col1, col2 = st.columns(2)

        fig1 = px.bar(
            fandom_interest,
            x="fandom_name",
            y="rata_rata_minat",
            title="Rata-rata Minat Berdasarkan Fandom",
            labels={
                "fandom_name": "Fandom",
                "rata_rata_minat": "Skor Minat"
            }
        )
        fig1.update_yaxes(range=[0, 5])

        col1.plotly_chart(fig1, use_container_width=True)

        fig2 = px.bar(
            category_interest,
            x="category_name",
            y="rata_rata_minat",
            title="Rata-rata Minat Berdasarkan Kategori Merchandise",
            labels={
                "category_name": "Kategori",
                "rata_rata_minat": "Skor Minat"
            }
        )
        fig2.update_yaxes(range=[0, 5])

        col2.plotly_chart(fig2, use_container_width=True)

        st.subheader("Detail Preferensi Fandom")

        st.dataframe(
            fandom_interest,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("Preferensi Kategori Merchandise")

        st.dataframe(
            category_interest,
            use_container_width=True,
            hide_index=True
        )

        st.divider()


        st.divider()

        st.subheader("Contoh Kebutuhan Bisnis yang Terjawab")

        st.write(
            "**Pertanyaan bisnis:** Fandom apa yang memiliki "
            "tingkat minat tertinggi untuk dipertimbangkan "
            "dalam pembuatan merchandise pada event berikutnya?"
        )

        query = """
SELECT
    df.fandom_name,
    AVG(fs.interest_score) AS rata_rata_minat,
    COUNT(fs.respondent_id) AS jumlah_responden
FROM FACT_SURVEY fs
JOIN DIM_FANDOM df
    ON fs.fandom_key = df.fandom_key
WHERE fs.event_key IN (
    SELECT event_key
    FROM DIM_EVENT
    WHERE event_name = %(event)s
)
GROUP BY df.fandom_name
ORDER BY rata_rata_minat DESC
LIMIT 5;
        """

        if selected_event == "Semua Event":
            query = """
SELECT
    df.fandom_name,
    AVG(fs.interest_score) AS rata_rata_minat,
    COUNT(fs.respondent_id) AS jumlah_responden
FROM FACT_SURVEY fs
JOIN DIM_FANDOM df
    ON fs.fandom_key = df.fandom_key
GROUP BY df.fandom_name
ORDER BY rata_rata_minat DESC
LIMIT 5;
            """

        st.markdown("**Query SQL:**")
        st.code(query, language="sql")

        if st.button("Jalankan Query Analisis"):
            engine = get_connection()

            if selected_event == "Semua Event":
                result = pd.read_sql(
                    query,
                    engine
                )
            else:
                result = pd.read_sql(
                    query,
                    engine,
                    params={"event": selected_event}
                )

            st.markdown("**Hasil Query:**")
            st.dataframe(
                result,
                use_container_width=True,
                hide_index=True
            )

            if not result.empty:
                top = result.iloc[0]

                st.success(
                    f"Fandom dengan minat tertinggi adalah "
                    f"{top['fandom_name']} dengan skor "
                    f"{top['rata_rata_minat']:.2f} dari 5."
                )
            else:
                st.info("Tidak ada hasil untuk filter event tersebut.")

        st.caption(
            "Data berasal dari survei simulasi sebanyak 100 responden."
        )

# ==================================================
# HALAMAN SUMBER DATA DAN ETL
# ==================================================

elif page == "Sumber Data & ETL":

    st.subheader("Sumber Data")

    source_data = pd.DataFrame({
        "Sumber": [
            "MySQL - merchandise_oltp",
            "CSV - survey_preferensi_merchandise.csv"
        ],
        "Isi Data": [
            "Fandom, kategori, produk, event, stok, dan transaksi",
            "Responden, event, fandom, kategori, dan skor minat"
        ],
        "Jenis Data": [
            "Data simulasi",
            "Data simulasi"
        ],
        "Pengelola (Asumsi)": [
            "Divisi Penjualan dan Persediaan",
            "Divisi Survei/Promosi"
        ]
    })

    st.dataframe(
        source_data,
        use_container_width=True,
        hide_index=True
    )


    st.divider()

    st.subheader("Arsitektur dan Alur Data")

    st.markdown("""
    **1. Sumber Data**
    
    - MySQL OLTP: data operasional penjualan dan persediaan.
    - CSV: data survei preferensi fandom.

    **2. Extract**

    Mengambil data dari MySQL dan file CSV menggunakan Python dan Pandas.

    **3. Transform**

    Membersihkan, menggabungkan, dan mengolah data untuk membentuk
    tabel dimensi dan fakta.

    **4. Load**

    Memasukkan data hasil transformasi ke MySQL Data Warehouse.

    **5. Visualisasi**

    Streamlit dan Plotly membaca Data Warehouse untuk menampilkan
    dashboard analisis.
    """)

    st.divider()

    st.subheader("Isi Data Warehouse")

    engine = get_connection()

    tables = [
        "DIM_DATE",
        "DIM_EVENT",
        "DIM_FANDOM",
        "DIM_CATEGORY",
        "DIM_PRODUCT",
        "FACT_SALES",
        "FACT_INVENTORY",
        "FACT_SURVEY"
    ]

    table_counts = []

    for table in tables:
        count = pd.read_sql(
            f"SELECT COUNT(*) AS total FROM {table}",
            engine
        )["total"].iloc[0]

        table_counts.append({
            "Nama Tabel": table,
            "Jumlah Data": count
        })

    st.dataframe(
        pd.DataFrame(table_counts),
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    st.subheader("Proses ETL")

    etl_info = pd.DataFrame({
        "Tahap": [
            "Extract",
            "Transform",
            "Load",
            "Dashboard"
        ],
        "Teknologi": [
            "Python, Pandas, SQLAlchemy",
            "Python, Pandas",
            "SQLAlchemy, MySQL",
            "Streamlit, Plotly"
        ],
        "Fungsi": [
            "Mengambil data dari sumber",
            "Membersihkan dan mengolah data",
            "Menyimpan data ke Data Warehouse",
            "Menampilkan hasil analisis"
        ]
    })

    st.dataframe(
        etl_info,
        use_container_width=True,
        hide_index=True
    )

    
    st.markdown("""
    **Jadwal ETL:** dijalankan secara manual ketika data sumber
    diperbarui.
    """)

    st.info(
        "ETL dijalankan secara manual melalui tombol di bawah. "
        "Proses ini akan memperbarui isi Data Warehouse."
    )

    st.divider()

    st.subheader("Jalankan Proses ETL")

    if st.button("▶ Jalankan ETL Sekarang", type="primary"):

        with st.spinner(
            "Sedang menjalankan Extract, Transform, dan Load..."
        ):
            try:
                result = subprocess.run(
                    [sys.executable, str(ETL_SCRIPT)],
                    cwd=str(ETL_DIR),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=600
                )

                st.session_state["etl_output"] = (
                    result.stdout + "\n" + result.stderr
                )

                st.session_state["etl_success"] = (
                    result.returncode == 0
                )

                if result.returncode == 0:
                    st.cache_data.clear()

            except subprocess.TimeoutExpired:
                st.session_state["etl_output"] = (
                    "Proses ETL melewati batas waktu 10 menit."
                )
                st.session_state["etl_success"] = False

            except Exception as e:
                st.session_state["etl_output"] = str(e)
                st.session_state["etl_success"] = False

        st.rerun()

    if "etl_success" in st.session_state:

        if st.session_state["etl_success"]:
            st.success("ETL berhasil dijalankan! Data Warehouse telah diperbarui.")
        else:
            st.error("ETL gagal dijalankan. Periksa pesan error berikut.")

        with st.expander("Lihat Log Proses ETL", expanded=True):
            st.code(
                st.session_state["etl_output"],
                language="text"
            )

    st.divider()

    if st.button("Muat Ulang Data Dashboard"):
        st.cache_data.clear()
        st.rerun()
