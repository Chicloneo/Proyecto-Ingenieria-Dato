import os
import mysql.connector
import numpy as np
import pandas as pd
from mysql.connector.abstracts import MySQLCursorAbstract
from pathlib import Path
from dotenv import load_dotenv

DATA_DIR = Path(__file__).parents[3].resolve() / "data"
CLUSTER_DATA_PATH = DATA_DIR / "datos_clusterizados.csv"
FULL_DATA_PATH = DATA_DIR / "catalogo_enriquecido.xlsx"

TABLE_NAME = "medicamentos"

load_dotenv()
CONN_CONFIG = {
    "host": "db",
    "port": 3306,
    "user": os.getenv("SQL_USER"),
    "password": os.getenv("SQL_PASSWORD"),
    "database": "MUIAAp_2026",
    "charset": "utf8mb4",
    "connection_timeout": 10,
    "autocommit": False,
}

def read_data(path: Path) -> pd.DataFrame:
    '''Creates a dataframe from the path of a CSV containing ";" as separator'''

    if not path.is_file():
        raise FileNotFoundError(f"No se encontró el CSV: {path.resolve()}")

    df = pd.read_csv(path, sep=";", encoding="utf-8")
    return df

def add_image_urls(df: pd.DataFrame, urls_data_path: Path = FULL_DATA_PATH) -> pd.DataFrame:
    '''Adds the images urls from the path specified into the clusters dataframe'''

    df_images_urls = pd.read_excel(urls_data_path)
    columns_add = ["nombre", "url_foto_materiales"]

    final_df = pd.merge(
        df,
        df_images_urls[columns_add],
        on="nombre",
        how="left",  # Keep data from the clusters dataframe
    )
    return final_df



def rename_columns(df: pd.DataFrame) -> pd.DataFrame:
    '''Returns a copy dataframe with column names adapted to sql standards'''

    column_mapping = {
        "nombre": "nombre",
        "pactivos": "principios_activos",
        "labtitular": "laboratorio_titular",
        "labcomercializador": "laboratorio_comercializador",
        "dosis (mg)": "dosis_mg",
        "forma_farmaceutica_simplificada": "forma_farmaceutica",
        "estado_aut": "estado_autorizacion",
        "estado_rev": "estado_revision",
        "vias_administracion": "via_administracion",
        "comercializado": "comercializado",
        "generico": "generico",
        "afecta_conduccion": "afecta_conduccion",
        "num_principios_activos": "num_principios_activos",
        "num_excipientes": "num_excipientes",
        "Volumen_Informativo": "volumen_informativo",
        "Complejidad_Desglose": "complejidad_desglose",
        "Indicador_Riesgo": "indicador_riesgo",
        "Estado": "estado",
        "Precio venta al público con IVA": "precio_venta_publico_iva",
        "Tratamiento de larga duración": "tratamiento_larga_duracion",
        "cluster": "cluster",
        "url_foto_materiales": "url_imagen",
    }

    df_load = df.rename(columns=column_mapping).copy()
    return df_load

def get_create_table_query() -> str:
    create_table_sql = f"""
    CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        nombre VARCHAR(512) NOT NULL,
        principios_activos VARCHAR(255) NOT NULL,
        laboratorio_titular VARCHAR(255) NOT NULL,
        laboratorio_comercializador VARCHAR(255) NOT NULL,
        dosis_mg DECIMAL(10, 2) NOT NULL,
        forma_farmaceutica VARCHAR(150) NOT NULL,
        estado_autorizacion SMALLINT NOT NULL,
        estado_revision SMALLINT NOT NULL,
        via_administracion VARCHAR(150) NOT NULL,
        comercializado TINYINT NOT NULL,
        generico TINYINT NOT NULL,
        afecta_conduccion TINYINT NOT NULL,
        num_principios_activos SMALLINT NOT NULL,
        num_excipientes SMALLINT NOT NULL,
        volumen_informativo INT NOT NULL,
        complejidad_desglose SMALLINT NOT NULL,
        indicador_riesgo SMALLINT NOT NULL,
        estado VARCHAR(100) NOT NULL,
        precio_venta_publico_iva DECIMAL(10, 2) NOT NULL,
        tratamiento_larga_duracion TINYINT NOT NULL,
        cluster INT NOT NULL,
        url_imagen VARCHAR(255),
        fecha_insercion DATETIME DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """
    return create_table_sql

def get_insert_query(df: pd.DataFrame) -> str:
    columns = list(df.columns)
    quoted_columns = ", ".join(f"`{column}`" for column in columns)
    placeholders = ", ".join(["%s"] * len(columns))
    insert_sql = f"INSERT INTO {TABLE_NAME} ({quoted_columns}) VALUES ({placeholders})"

    return insert_sql

def get_rows(df: pd.DataFrame) -> list[tuple]:
    '''Returns the rows of the dataframe in format compatible with MySQL.
    Convierte nulos a NULL de sql'''

    rows = []
    for record in df.to_dict(orient="records"):
        row = tuple(
            None if pd.isna(value) else value.item() if hasattr(value, "item") else value
            for value in record.values()
        )
        rows.append(row)
    return rows

def load_to_mysql(df: pd.DataFrame, create: str, insert: str, rows: list[tuple]) -> None:
    conn = None
    cursor = None
    try:
        # Connect
        conn = mysql.connector.connect(**CONN_CONFIG)
        cursor = conn.cursor()
        cursor.execute(create)

        # Check database before insert
        cursor.execute(f"SELECT COUNT(*) FROM {TABLE_NAME}")
        count_before_insert = cursor.fetchone()[0]

        cursor.executemany(insert, rows)

        # Check database after insert
        cursor.execute(f"SELECT COUNT(*) FROM {TABLE_NAME}")
        count_after_insert = cursor.fetchone()[0]
        if (count_after_insert - count_before_insert) != len(df):
            raise ValueError(f"El recuento no coincide: SQL={count_after_insert - count_before_insert}, CSV={len(df)}")

        conn.commit()
        print(f"Carga confirmada: {count_after_insert - count_before_insert} filas en {CONN_CONFIG['database']}.{TABLE_NAME}")
    except Exception:
        if conn is not None and conn.is_connected():
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None and conn.is_connected():
            conn.close()

def main():
    df = read_data(CLUSTER_DATA_PATH)
    #df = add_image_urls(df, FULL_DATA_PATH)
    #Basta con mantener la columna de las urls desde el principio, y 
    # hacer el kmeans sin dicha columna
    df = rename_columns(df)

    create_query = get_create_table_query()
    insert_query = get_insert_query(df)
    rows = get_rows(df)

    load_to_mysql(df, create_query, insert_query, rows)


if __name__ == "__main__":
    main()