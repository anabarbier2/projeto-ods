import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

# Por padrão, o banco fica em dados/observatorio_ods.db.
# DATABASE_URL pode sobrescrever esse caminho, se necessário.
PASTA_DADOS = ROOT_DIR / "dados"
PASTA_DADOS.mkdir(parents=True, exist_ok=True)
BANCO_PADRAO = PASTA_DADOS / "observatorio_ods.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BANCO_PADRAO.as_posix()}")

if not DATABASE_URL.startswith("sqlite:"):
    raise RuntimeError(
        "Esta versão foi configurada para SQLite. Ajuste DATABASE_URL no .env "
        "para começar com sqlite:///dados/observatorio_ods.db."
    )


class Base(DeclarativeBase):
    pass


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
    echo=False,
)


@event.listens_for(engine, "connect")
def ativar_chaves_estrangeiras(dbapi_connection, connection_record):
    """Ativa a validação de chaves estrangeiras em cada conexão SQLite."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def criar_tabelas():
    """Cria as tabelas declaradas em database/modelos.py."""
    from database import modelos  # noqa: F401
    Base.metadata.create_all(bind=engine)
