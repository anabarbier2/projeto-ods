
from sqlalchemy import select, func

from database.conexao import SessionLocal
from database.modelos import (
    Estado,
    Municipio,
    ODS,
    Indicador,
    ObservacaoIndicador,
    PontuacaoODS,
    PontuacaoMunicipal,
)


REGIOES = {
    "Norte": ["AC", "AP", "AM", "PA", "RO", "RR", "TO"],
    "Nordeste": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
    "Centro-Oeste": ["DF", "GO", "MT", "MS"],
    "Sudeste": ["ES", "MG", "RJ", "SP"],
    "Sul": ["PR", "RS", "SC"],
}

CAPITAIS = [
    "Rio Branco", "Maceió", "Macapá", "Manaus", "Salvador",
    "Fortaleza", "Brasília", "Vitória", "Goiânia", "São Luís",
    "Cuiabá", "Campo Grande", "Belo Horizonte", "Belém",
    "João Pessoa", "Curitiba", "Recife", "Teresina",
    "Rio de Janeiro", "Natal", "Porto Alegre", "Porto Velho",
    "Boa Vista", "Florianópolis", "São Paulo", "Aracaju", "Palmas",
]


def listar_ods():
    with SessionLocal() as db:
        return db.execute(
            select(ODS).order_by(ODS.numero)
        ).scalars().all()


def listar_estados():
    with SessionLocal() as db:
        return db.execute(
            select(Estado).order_by(Estado.nome)
        ).scalars().all()


def buscar_municipios(nome):
    if not nome:
        return []

    with SessionLocal() as db:
        consulta = (
            select(Municipio, Estado)
            .join(Estado, Municipio.estado_id == Estado.id)
            .where(Municipio.nome.ilike(f"%{nome}%"))
            .order_by(Municipio.nome, Estado.nome)
            .limit(30)
        )

        return [
            {
                "id": municipio.id,
                "nome": municipio.nome,
                "uf": estado.uf,
                "estado": estado.nome,
            }
            for municipio, estado in db.execute(consulta).all()
        ]


def consultar_dados_municipio(municipio_id, ods_numero=None):
    with SessionLocal() as db:
        resultado = db.execute(
            select(Municipio, Estado)
            .join(Estado, Municipio.estado_id == Estado.id)
            .where(Municipio.id == municipio_id)
        ).first()

        if not resultado:
            return None

        municipio, estado = resultado

        consulta_pontuacao = (
            select(ODS, PontuacaoODS)
            .outerjoin(
                PontuacaoODS,
                (PontuacaoODS.ods_id == ODS.id)
                & (PontuacaoODS.municipio_id == municipio_id),
            )
            .order_by(ODS.numero)
        )

        if ods_numero is not None:
            consulta_pontuacao = consulta_pontuacao.where(
                ODS.numero == ods_numero
            )

        pontuacoes = db.execute(consulta_pontuacao).all()

        consulta_indicadores = (
            select(Indicador, ObservacaoIndicador)
            .join(
                ObservacaoIndicador,
                ObservacaoIndicador.indicador_id == Indicador.id,
            )
            .where(ObservacaoIndicador.municipio_id == municipio_id)
            .order_by(Indicador.numero_no_ods, Indicador.nome)
        )

        if ods_numero is not None:
            consulta_indicadores = consulta_indicadores.where(
                Indicador.numero_no_ods == ods_numero
            )

        indicadores = db.execute(consulta_indicadores).all()

        return {
            "id": municipio.id,
            "nome": municipio.nome,
            "uf": estado.uf,
            "estado": estado.nome,
            "pontuacoes": [
                {
                    "ods": ods.numero,
                    "nome_ods": ods.nome,
                    "pontuacao": (
                        float(pontuacao.pontuacao)
                        if pontuacao and pontuacao.pontuacao is not None
                        else None
                    ),
                    "edicao": pontuacao.edicao if pontuacao else None,
                }
                for ods, pontuacao in pontuacoes
            ],
            "indicadores": [
                {
                    "id": indicador.id,
                    "codigo": indicador.codigo,
                    "nome": indicador.nome,
                    "ods": indicador.numero_no_ods,
                    "unidade": indicador.unidade_medida,
                    "ano": observacao.ano_referencia,
                    "valor_bruto": (
                        float(observacao.valor_bruto)
                        if observacao.valor_bruto is not None else None
                    ),
                    "valor_normalizado": (
                        float(observacao.valor_normalizado)
                        if observacao.valor_normalizado is not None else None
                    ),
                    "classificacao": observacao.classificacao,
                }
                for indicador, observacao in indicadores
            ],
        }


def consultar_ods_capitais(ods_numero):
    with SessionLocal() as db:
        consulta = (
            select(Municipio, Estado, PontuacaoODS)
            .join(Estado, Municipio.estado_id == Estado.id)
            .join(
                PontuacaoODS,
                PontuacaoODS.municipio_id == Municipio.id,
            )
            .join(ODS, PontuacaoODS.ods_id == ODS.id)
            .where(
                ODS.numero == ods_numero,
                Municipio.nome.in_(CAPITAIS),
            )
            .order_by(Municipio.nome)
        )

        return [
            {
                "municipio": municipio.nome,
                "uf": estado.uf,
                "pontuacao": (
                    float(pontuacao.pontuacao)
                    if pontuacao.pontuacao is not None else None
                ),
                "edicao": pontuacao.edicao,
            }
            for municipio, estado, pontuacao in db.execute(consulta).all()
        ]


def consultar_ods_estados(ods_numero):
    with SessionLocal() as db:
        consulta = (
            select(
                Estado.nome,
                Estado.uf,
                func.avg(PontuacaoODS.pontuacao),
                func.count(PontuacaoODS.id),
            )
            .join(Municipio, Municipio.estado_id == Estado.id)
            .join(
                PontuacaoODS,
                PontuacaoODS.municipio_id == Municipio.id,
            )
            .join(ODS, PontuacaoODS.ods_id == ODS.id)
            .where(ODS.numero == ods_numero)
            .group_by(Estado.id, Estado.nome, Estado.uf)
            .order_by(Estado.nome)
        )

        return [
            {
                "estado": nome,
                "uf": uf,
                "pontuacao_media": float(media) if media is not None else None,
                "municipios_considerados": quantidade,
            }
            for nome, uf, media, quantidade in db.execute(consulta).all()
        ]


def consultar_regiao(regiao):
    ufs = REGIOES.get(regiao)

    if not ufs:
        return []

    with SessionLocal() as db:
        consulta = (
            select(Municipio, Estado, PontuacaoMunicipal)
            .join(Estado, Municipio.estado_id == Estado.id)
            .outerjoin(
                PontuacaoMunicipal,
                PontuacaoMunicipal.municipio_id == Municipio.id,
            )
            .where(Estado.uf.in_(ufs))
            .order_by(Estado.nome, Municipio.nome)
        )

        return [
            {
                "id": municipio.id,
                "municipio": municipio.nome,
                "estado": estado.nome,
                "uf": estado.uf,
                "pontuacao_geral": (
                    float(pontuacao.pontuacao_geral)
                    if pontuacao and pontuacao.pontuacao_geral is not None
                    else None
                ),
                "nivel": (
                    pontuacao.nivel_desenvolvimento
                    if pontuacao else None
                ),
            }
            for municipio, estado, pontuacao in db.execute(consulta).all()
        ]


def consultar_estado(uf):
    with SessionLocal() as db:
        consulta = (
            select(Municipio, Estado, PontuacaoMunicipal)
            .join(Estado, Municipio.estado_id == Estado.id)
            .outerjoin(
                PontuacaoMunicipal,
                PontuacaoMunicipal.municipio_id == Municipio.id,
            )
            .where(Estado.uf == uf.upper())
            .order_by(Municipio.nome)
        )

        return [
            {
                "id": municipio.id,
                "municipio": municipio.nome,
                "uf": estado.uf,
                "pontuacao_geral": (
                    float(pontuacao.pontuacao_geral)
                    if pontuacao and pontuacao.pontuacao_geral is not None
                    else None
                ),
                "nivel": (
                    pontuacao.nivel_desenvolvimento
                    if pontuacao else None
                ),
            }
            for municipio, estado, pontuacao in db.execute(consulta).all()
        ]
