from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.conexao import Base


class ODS(Base):
    __tablename__ = "ods"

    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    nome: Mapped[str] = mapped_column(String(180), nullable=False)
    descricao: Mapped[str | None] = mapped_column(Text)

    indicadores = relationship("Indicador", back_populates="ods")


class Estado(Base):
    __tablename__ = "estados"

    id: Mapped[int] = mapped_column(primary_key=True)
    uf: Mapped[str] = mapped_column(String(2), unique=True, nullable=False)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)

    municipios = relationship("Municipio", back_populates="estado")


class Municipio(Base):
    __tablename__ = "municipios"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo_ibge: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    nome: Mapped[str] = mapped_column(String(160), nullable=False)
    populacao_2022: Mapped[int | None] = mapped_column(BigInteger)
    estado_id: Mapped[int] = mapped_column(ForeignKey("estados.id"), nullable=False)

    estado = relationship("Estado", back_populates="municipios")


class FonteDados(Base):
    __tablename__ = "fontes_dados"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    instituicao: Mapped[str | None] = mapped_column(String(180))
    url: Mapped[str | None] = mapped_column(Text)
    tipo: Mapped[str | None] = mapped_column(String(60))


class Indicador(Base):
    __tablename__ = "indicadores"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    numero_no_ods: Mapped[int | None] = mapped_column(Integer)
    ods_id: Mapped[int] = mapped_column(ForeignKey("ods.id"), nullable=False)
    nome: Mapped[str] = mapped_column(String(300), nullable=False)
    valor_alvo: Mapped[float | None] = mapped_column(Numeric(20, 6))
    limiar_verde: Mapped[float | None] = mapped_column(Numeric(20, 6))
    limiar_vermelho: Mapped[float | None] = mapped_column(Numeric(20, 6))
    limite_inferior: Mapped[float | None] = mapped_column(Numeric(20, 6))
    escala: Mapped[str | None] = mapped_column(String(30))
    justificativa_valor_alvo: Mapped[str | None] = mapped_column(Text)
    fonte_original: Mapped[str | None] = mapped_column(Text)
    unidade_medida: Mapped[str | None] = mapped_column(String(180))
    descricao: Mapped[str | None] = mapped_column(Text)
    metodo_calculo: Mapped[str | None] = mapped_column(Text)
    data_ultima_atualizacao: Mapped[Date | None] = mapped_column(Date)
    nota_metodologica: Mapped[str | None] = mapped_column(Text)

    ods = relationship("ODS", back_populates="indicadores")


class Importacao(Base):
    __tablename__ = "importacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    fonte_id: Mapped[int] = mapped_column(ForeignKey("fontes_dados.id"), nullable=False)
    arquivo: Mapped[str] = mapped_column(String(255), nullable=False)
    data_importacao: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    mensagem: Mapped[str | None] = mapped_column(Text)


class ObservacaoIndicador(Base):
    __tablename__ = "observacoes_indicadores"
    __table_args__ = (
        UniqueConstraint(
            "municipio_id",
            "indicador_id",
            "fonte_id",
            "ano_referencia",
            name="uq_observacao_municipio_indicador_fonte_ano",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    municipio_id: Mapped[int] = mapped_column(ForeignKey("municipios.id"), nullable=False)
    indicador_id: Mapped[int] = mapped_column(ForeignKey("indicadores.id"), nullable=False)
    fonte_id: Mapped[int] = mapped_column(ForeignKey("fontes_dados.id"), nullable=False)
    importacao_id: Mapped[int | None] = mapped_column(ForeignKey("importacoes.id"))
    ano_referencia: Mapped[int] = mapped_column(Integer, nullable=False)
    valor_bruto: Mapped[float | None] = mapped_column(Numeric(20, 6))
    valor_normalizado: Mapped[float | None] = mapped_column(Numeric(20, 6))
    classificacao: Mapped[str | None] = mapped_column(String(30))


class PontuacaoMunicipal(Base):
    __tablename__ = "pontuacoes_municipais"
    __table_args__ = (
        UniqueConstraint("municipio_id", "edicao", name="uq_pontuacao_municipal_edicao"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    municipio_id: Mapped[int] = mapped_column(ForeignKey("municipios.id"), nullable=False)
    edicao: Mapped[str] = mapped_column(String(30), nullable=False)
    pontuacao_geral: Mapped[float | None] = mapped_column(Numeric(12, 6))
    nivel_desenvolvimento: Mapped[str | None] = mapped_column(String(100))
    classificacao: Mapped[int | None] = mapped_column(Integer)
    valores_faltantes: Mapped[int | None] = mapped_column(Integer)
    percentual_valores_faltantes: Mapped[float | None] = mapped_column(Numeric(8, 4))


class PontuacaoODS(Base):
    __tablename__ = "pontuacoes_ods"
    __table_args__ = (
        UniqueConstraint("municipio_id", "ods_id", "edicao", name="uq_pontuacao_ods_edicao"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    municipio_id: Mapped[int] = mapped_column(ForeignKey("municipios.id"), nullable=False)
    ods_id: Mapped[int] = mapped_column(ForeignKey("ods.id"), nullable=False)
    edicao: Mapped[str] = mapped_column(String(30), nullable=False)
    pontuacao: Mapped[float | None] = mapped_column(Numeric(12, 6))
