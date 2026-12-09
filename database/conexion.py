from sqlalchemy import create_engine

DB_URL = "postgresql+psycopg2://postgres:123456@localhost:5432/matriz_unica_db"

# La base está en UTF8, así que el cliente también debe usar UTF8.
engine = create_engine(
    DB_URL,
    connect_args={"client_encoding": "utf8"}
)


def obtener_motor():
    return engine