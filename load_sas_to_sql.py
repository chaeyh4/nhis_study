from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
import os
import pandas as pd
import pyreadstat

server = "localhost"
port = 1433
username = "sa"
password_plain = "KoreaJapan44@"   
password = quote_plus(password_plain)

# 1) master DB Connect Engine (AUTOCOMMIT On)
engine_master = create_engine(
    f"mssql+pymssql://{username}:{password}@{server}:{port}/master",
    isolation_level="AUTOCOMMIT"  
)

with engine_master.connect() as conn:
    # DB exist?
    result = conn.execute(text("SELECT DB_ID('nhisnsc2013original')"))
    dbid = result.scalar()

    # CREATE DATABASE 
    if dbid is None:
        print("Database 'nhisnsc2013original' does not exist. Creating...")
        conn.execute(text("CREATE DATABASE nhisnsc2013original"))
    else:
        print("Database 'nhisnsc2013original' already exists.")

# 2) RAW DB Engine
engine_raw = create_engine(
    f"mssql+pymssql://{username}:{password}@{server}:{port}/nhisnsc2013original"
)
print("Connected to nhisnsc2013original successfully.")



# ====== Function: Year SAS File to SQL Server ======

def collect_all_columns(base_dir, filename_pattern, years):
    """
    return all column in year files
    """
    all_cols = set()

    for y in years:
        sas_path = os.path.join(base_dir, filename_pattern.format(year=y))
        print(f"[INFO] Scanning columns for year {y}: {sas_path}")

        if not os.path.exists(sas_path):
            print(f"[WARN] File not found, skipping: {sas_path}")
            continue

        # read only one column -> for column check
        _, meta = pyreadstat.read_sas7bdat(sas_path, metadataonly=True)
        all_cols.update(meta.column_names)

    all_cols = list(all_cols)
    print(f"[INFO] Total {len(all_cols)} columns found across years.")
    return all_cols

def load_sas_years_to_sql(
    engine,
    schema,
    table_name,
    base_dir,
    filename_pattern,   # 예: "nhid_gj_{year}.sas7bdat"
    years,
    all_columns        
):
    first_year = True

    for y in years:
        sas_path = os.path.join(base_dir, filename_pattern.format(year=y))
        print(f"[INFO] Reading SAS file for year {y}: {sas_path}")

        if not os.path.exists(sas_path):
            print(f"[WARN] File not found, skipping: {sas_path}")
            continue

        # 1) Read SAS
        df, meta = pyreadstat.read_sas7bdat(sas_path)
        print(f"[INFO] Loaded {len(df):,} rows for year {y}")

        # 2) Column Sort
        #    SQL NULL
        for col in all_columns:
            if col not in df.columns:
                df[col] = pd.NA

        
        df = df[all_columns]

        # 3) SQL append
        if_exists_mode = "replace" if first_year else "append"

        print(
            f"[INFO] Writing to SQL table {schema}.{table_name} "
            f"(if_exists='{if_exists_mode}')"
        )

        df.to_sql(
            name=table_name,
            con=engine,
            schema=schema,
            if_exists=if_exists_mode,
            index=False
        )

        print(f"[INFO] Finished writing year {y} to {schema}.{table_name}")
        first_year = False

    print(f"[DONE] All available years loaded into {schema}.{table_name}")




if __name__ == "__main__":
    base_dir = "/Volumes/chaeyh_ex/cohort1.0"
    schema   = "dbo"
    years    = range(2002, 2014)  # 2002~2013

    # 1) Column List
    all_cols_gj = collect_all_columns(
        base_dir         = base_dir,
        filename_pattern = "nhid_gj_{year}.sas7bdat",
        years            = years
    )

    # 2) Data Append
    load_sas_years_to_sql(
        engine           = engine_raw,
        schema           = schema,
        table_name       = "NHID_GJ",
        base_dir         = base_dir,
        filename_pattern = "nhid_gj_{year}.sas7bdat",
        years            = years,
        all_columns      = all_cols_gj
    )