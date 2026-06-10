import re
import io
import pandas as pd
import streamlit as st

# =====================================================
# CONFIG
# =====================================================

st.set_page_config(
    page_title="Phân Tích Điều Chuyển",
    layout="wide"
)

st.title("📦 PHÂN Tích Điều Chuyển Hàng")

uploaded_file = st.file_uploader(
    "Upload file MISA (.xlsx)",
    type=["xlsx"]
)

# =====================================================
# TÁCH MÃ HÀNG
# =====================================================

def extract_base_code(sku):

    if pd.isna(sku):
        return None

    sku = str(sku).strip().upper()

    m = re.search(
        r"^([A-Z]{4}).*?([A-Z]\d{3})\d$",
        sku
    )

    if m:
        return f"{m.group(1)}-{m.group(2)}"

    return None


# =====================================================
# TÁCH SIZE
# =====================================================

def extract_size(sku):

    if pd.isna(sku):
        return None

    sku = str(sku).strip().upper()

    m = re.search(
        r"([3-4]\d)$",
        sku
    )

    if m:

        size = m.group(1)

        if size in [
            "35", "36", "37", "38", "39",
            "40", "41", "42", "43", "44"
        ]:
            return size

    return None


# =====================================================
# LOAD MISA
# =====================================================

def load_misa_sheet(file_obj, sheet_name):

    df = pd.read_excel(
        file_obj,
        sheet_name=sheet_name,
        header=[7, 8]
    )

    result = pd.DataFrame()

    result["SKU"] = df[
        ("Mã SKU", "Unnamed: 0_level_1")
    ].astype(str)

    result["TEN_HANG"] = df[
        ("Tên hàng hóa", "Unnamed: 1_level_1")
    ]

    result["NHOM_HANG"] = df[
        ("Nhóm hàng hóa", "Unnamed: 3_level_1")
    ]

    result["TON_DAU"] = pd.to_numeric(
        df[
            ("Tồn đầu kỳ", "Unnamed: 4_level_1")
        ],
        errors="coerce"
    ).fillna(0)

    result["NHAP"] = pd.to_numeric(
        df[
            ("Nhập trong kỳ", "Tổng")
        ],
        errors="coerce"
    ).fillna(0)

    result["XUAT"] = pd.to_numeric(
        df[
            ("Xuất trong kỳ", "Tổng")
        ],
        errors="coerce"
    ).fillna(0)

    result["BAN_HANG"] = pd.to_numeric(
        df[
            ("Xuất trong kỳ", "Bán hàng")
        ],
        errors="coerce"
    ).fillna(0)

    result["TON_CUOI"] = pd.to_numeric(
        df[
            ("Tồn cuối kỳ", "Unnamed: 20_level_1")
        ],
        errors="coerce"
    ).fillna(0)

    result["MA_HANG"] = result["SKU"].apply(
        extract_base_code
    )

    result["SIZE"] = result["SKU"].apply(
        extract_size
    )

    result = result[
        result["MA_HANG"].notna()
    ].copy()

    return result


# =====================================================
# RUN
# =====================================================

if uploaded_file is not None:

    if st.button("🚀 PHÂN TÍCH"):

        with st.spinner("Đang xử lý..."):

            # =================================================
            # LOAD
            # =================================================

            df3 = load_misa_sheet(
                uploaded_file,
                "3_thang"
            )

            uploaded_file.seek(0)

            df6 = load_misa_sheet(
                uploaded_file,
                "6_thang"
            )

            # =================================================
            # PART 2
            # =================================================

            summary_3 = (
                df3.groupby(
                    "MA_HANG",
                    as_index=False
                )
                .agg(
                    BAN_3=("BAN_HANG", "sum"),
                    TON_3=("TON_CUOI", "sum"),
                    NHAP_3=("NHAP", "sum")
                )
            )

            summary_6 = (
                df6.groupby(
                    "MA_HANG",
                    as_index=False
                )
                .agg(
                    BAN_6=("BAN_HANG", "sum"),
                    TON_6=("TON_CUOI", "sum"),
                    NHAP_6=("NHAP", "sum")
                )
            )

            df_summary = pd.merge(
                summary_3,
                summary_6,
                on="MA_HANG",
                how="outer"
            )

            for col in [
                "BAN_3",
                "TON_3",
                "NHAP_3",
                "BAN_6",
                "TON_6",
                "NHAP_6"
            ]:
                df_summary[col] = (
                    pd.to_numeric(
                        df_summary[col],
                        errors="coerce"
                    )
                    .fillna(0)
                )

            # =================================================
            # PART 3
            # =================================================

            df_summary["ST_3"] = (
                df_summary["BAN_3"]
                /
                (
                    df_summary["BAN_3"]
                    +
                    df_summary["TON_3"]
                )
            )

            df_summary["ST_6"] = (
                df_summary["BAN_6"]
                /
                (
                    df_summary["BAN_6"]
                    +
                    df_summary["TON_6"]
                )
            )

            df_summary["ST_3"] = (
                df_summary["ST_3"]
                .fillna(0)
                * 100
            ).round(1)

            df_summary["ST_6"] = (
                df_summary["ST_6"]
                .fillna(0)
                * 100
            ).round(1)

            # =================================================
            # PART 4
            # =================================================

            def classify(row):

                if (
                    row["BAN_6"] >= 6
                    or
                    row["ST_6"] >= 70
                ):
                    return "TOT"

                if (
                    row["BAN_6"] >= 1
                    or
                    row["ST_6"] >= 25
                ):
                    return "PASS"

                return "FAIL"

            df_summary["PHAN_LOAI"] = (
                df_summary.apply(
                    classify,
                    axis=1
                )
            )

            # =================================================
            # PART 5
            # =================================================

            df_sku = df6[
                [
                    "SKU",
                    "MA_HANG",
                    "SIZE",
                    "BAN_HANG",
                    "TON_CUOI"
                ]
            ].copy()

            df_sku.rename(
                columns={
                    "BAN_HANG": "BAN_6",
                    "TON_CUOI": "TON_6"
                },
                inplace=True
            )

            df_sku["ST_6"] = (
                df_sku["BAN_6"]
                /
                (
                    df_sku["BAN_6"]
                    +
                    df_sku["TON_6"]
                )
            )

            df_sku["ST_6"] = (
                df_sku["ST_6"]
                .fillna(0)
                * 100
            ).round(1)

            df_sku = df_sku.merge(
                df_summary[
                    [
                        "MA_HANG",
                        "PHAN_LOAI"
                    ]
                ],
                on="MA_HANG",
                how="left"
            )

            # =================================================
            # PART 6
            # =================================================

            df_dieu = df_summary[
                (df_summary["BAN_3"] == 0)
                &
                (df_summary["BAN_6"] == 0)
                &
                (df_summary["TON_6"] > 0)
                &
                (df_summary["NHAP_3"] == 0)
            ].copy()

            # =================================================
            # PART 7
            # =================================================

            df_dieu["DE_XUAT_DIEU"] = (
                df_dieu["TON_6"]
            )

            df_mahang = df_dieu.copy()

            # =================================================
            # PART 9
            # =================================================

            ma_can_dieu = set(
                df_dieu["MA_HANG"]
                .unique()
            )

            df_dieu_sku = (
                df6[
                    df6["MA_HANG"]
                    .isin(ma_can_dieu)
                ]
                .copy()
            )

            df_dieu_sku = df_dieu_sku[
                df_dieu_sku["TON_CUOI"] > 0
            ]

            df_dieu_sku = (
                df_dieu_sku.groupby(
                    [
                        "SKU",
                        "MA_HANG",
                        "SIZE"
                    ],
                    as_index=False
                )
                .agg(
                    TON_6=(
                        "TON_CUOI",
                        "sum"
                    )
                )
            )

            # =================================================
            # PART 14
            # GIỮ LẠI 1 ĐÔI
            # =================================================

            df_dieu_sku["DE_XUAT_DIEU"] = (
                df_dieu_sku["TON_6"]
                .apply(
                    lambda x:
                    0
                    if x <= 1
                    else x - 1
                )
            )

            df_dieu_sku = df_dieu_sku[
                df_dieu_sku["DE_XUAT_DIEU"] > 0
            ].copy()

            # =================================================
            # PART 11
            # =================================================

            df_master = (
                df6[
                    [
                        "MA_HANG",
                        "TEN_HANG",
                        "NHOM_HANG"
                    ]
                ]
                .drop_duplicates(
                    subset=["MA_HANG"]
                )
            )

            df_mahang = df_mahang.merge(
                df_master,
                on="MA_HANG",
                how="left"
            )

            df_dieu_sku = df_dieu_sku.merge(
                df6[
                    [
                        "SKU",
                        "TEN_HANG",
                        "NHOM_HANG"
                    ]
                ]
                .drop_duplicates(
                    subset=["SKU"]
                ),
                on="SKU",
                how="left"
            )

            # =================================================
            # SHEET 3
            # =================================================

            df_de_xuat = (
                df_dieu_sku[
                    [
                        "SKU",
                        "TEN_HANG",
                        "NHOM_HANG",
                        "SIZE",
                        "TON_6",
                        "DE_XUAT_DIEU"
                    ]
                ]
                .copy()
            )

            df_de_xuat.insert(
                0,
                "STT",
                range(
                    1,
                    len(df_de_xuat) + 1
                )
            )

            # =================================================
            # EXPORT
            # =================================================

            output = io.BytesIO()

            with pd.ExcelWriter(
                output,
                engine="openpyxl"
            ) as writer:

                df_mahang.to_excel(
                    writer,
                    sheet_name="TONG_HOP_MA_HANG",
                    index=False
                )

                df_dieu_sku.to_excel(
                    writer,
                    sheet_name="SKU_DIEU_CHUYEN",
                    index=False
                )

                df_de_xuat.to_excel(
                    writer,
                    sheet_name="DE_XUAT_DIEU_CHUYEN",
                    index=False
                )

            output.seek(0)

            st.success("✅ Hoàn thành")

            st.metric(
                "Số mã hàng đề xuất",
                len(df_mahang)
            )

            st.metric(
                "Số SKU đề xuất",
                len(df_dieu_sku)
            )

            st.download_button(
                label="📥 TẢI FILE KẾT QUẢ",
                data=output,
                file_name="De_xuat_dieu_chuyen.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
