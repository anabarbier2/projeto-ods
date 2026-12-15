
from sqlalchemy import select

from database.conexao import SessionLocal
from database.modelos import (
    Municipio,
    Estado,
    PontuacaoMunicipal,
    PontuacaoODS,
    ODS,
)


def buscar_painel_municipal(nome, uf, edicao="2026"):
    """Retorna os dados gerais e as pontuações ODS de um município."""

    with SessionLocal() as sessao:

        # Localiza o município e seu estado.
        consulta_municipio = (
            select(
                Municipio.id,
                Municipio.nome,
                Municipio.codigo_ibge,
                Estado.uf,
                Estado.nome.label("estado"),
                Municipio.populacao_2022,
            )
            .join(Estado, Municipio.estado_id == Estado.id)
            .where(
                Municipio.nome.ilike(nome.strip()),
                Estado.uf == uf.strip().upper(),
            )
        )

        municipio = sessao.execute(
            consulta_municipio
        ).mappings().first()

        if municipio is None:
            return None

        municipio_id = municipio["id"]

        # Busca a pontuação geral.
        consulta_geral = select(
            PontuacaoMunicipal.edicao,
            PontuacaoMunicipal.pontuacao_geral,
            PontuacaoMunicipal.nivel_desenvolvimento,
            PontuacaoMunicipal.classificacao,
            PontuacaoMunicipal.valores_faltantes,
            PontuacaoMunicipal.percentual_valores_faltantes,
        ).where(
            PontuacaoMunicipal.municipio_id == municipio_id,
            PontuacaoMunicipal.edicao == str(edicao),
        )

        pontuacao_geral = sessao.execute(
            consulta_geral
        ).mappings().first()

        # Busca as pontuações dos 17 ODS.
        consulta_ods = (
            select(
                ODS.numero,
                ODS.nome,
                PontuacaoODS.pontuacao,
            )
            .join(ODS, PontuacaoODS.ods_id == ODS.id)
            .where(
                PontuacaoODS.municipio_id == municipio_id,
                PontuacaoODS.edicao == str(edicao),
            )
            .order_by(ODS.numero)
        )

        pontuacoes_ods = sessao.execute(
            consulta_ods
        ).mappings().all()

        return {
            "municipio": dict(municipio),
            "pontuacao_geral": (
                dict(pontuacao_geral)
                if pontuacao_geral else None
            ),
            "ods": [dict(item) for item in pontuacoes_ods],
        }
