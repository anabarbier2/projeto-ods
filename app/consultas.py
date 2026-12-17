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


def obter_ultima_edicao_ods(db):
    return db.execute(
        select(func.max(PontuacaoODS.edicao))
    ).scalar_one_or_none()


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
        edicao_atual = obter_ultima_edicao_ods(db)

        consulta_pontuacao = (
            select(ODS, PontuacaoODS)
            .outerjoin(
                PontuacaoODS,
                (PontuacaoODS.ods_id == ODS.id)
                & (PontuacaoODS.municipio_id == municipio_id)
                & (PontuacaoODS.edicao == edicao_atual),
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
                        if observacao.valor_bruto is not None
                        else None
                    ),
                    "valor_normalizado": (
                        float(observacao.valor_normalizado)
                        if observacao.valor_normalizado is not None
                        else None
                    ),
                    "classificacao": observacao.classificacao,
                }
                for indicador, observacao in indicadores
            ],
        }


def consultar_ods_capitais(ods_numero):
    with SessionLocal() as db:
        edicao_atual = obter_ultima_edicao_ods(db)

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
                PontuacaoODS.edicao == edicao_atual,
            )
            .order_by(Municipio.nome)
        )

        return [
            {
                "municipio": municipio.nome,
                "uf": estado.uf,
                "pontuacao": (
                    float(pontuacao.pontuacao)
                    if pontuacao.pontuacao is not None
                    else None
                ),
                "edicao": pontuacao.edicao,
            }
            for municipio, estado, pontuacao in db.execute(consulta).all()
        ]


def consultar_ods_estados(ods_numero):
    with SessionLocal() as db:
        edicao_atual = obter_ultima_edicao_ods(db)

        consulta = (
            select(
                Estado.nome,
                Estado.uf,
                func.avg(PontuacaoODS.pontuacao),
                func.count(func.distinct(PontuacaoODS.municipio_id)),
            )
            .join(Municipio, Municipio.estado_id == Estado.id)
            .join(
                PontuacaoODS,
                PontuacaoODS.municipio_id == Municipio.id,
            )
            .join(ODS, PontuacaoODS.ods_id == ODS.id)
            .where(
                ODS.numero == ods_numero,
                PontuacaoODS.edicao == edicao_atual,
            )
            .group_by(Estado.id, Estado.nome, Estado.uf)
            .order_by(Estado.nome)
        )

        return [
            {
                "estado": nome,
                "uf": uf,
                "pontuacao_media": (
                    float(media) if media is not None else None
                ),
                "municipios_considerados": quantidade,
                "edicao": edicao_atual,
            }
            for nome, uf, media, quantidade
            in db.execute(consulta).all()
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
                    if pontuacao
                    and pontuacao.pontuacao_geral is not None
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
                    if pontuacao
                    and pontuacao.pontuacao_geral is not None
                    else None
                ),
                "nivel": (
                    pontuacao.nivel_desenvolvimento
                    if pontuacao else None
                ),
            }
            for municipio, estado, pontuacao in db.execute(consulta).all()
        ]


def consultar_historico_indicador(indicador_id, municipio_id):
    with SessionLocal() as db:
        consulta = (
            select(Indicador, ObservacaoIndicador)
            .join(
                ObservacaoIndicador,
                ObservacaoIndicador.indicador_id == Indicador.id,
            )
            .where(
                Indicador.id == indicador_id,
                ObservacaoIndicador.municipio_id == municipio_id,
            )
            .order_by(ObservacaoIndicador.ano_referencia)
        )

        resultados = db.execute(consulta).all()

        if not resultados:
            return None

        indicador = resultados[0][0]

        return {
            "id": indicador.id,
            "nome": indicador.nome,
            "codigo": indicador.codigo,
            "unidade": indicador.unidade_medida,
            "historico": [
                {
                    "ano": observacao.ano_referencia,
                    "valor_bruto": (
                        float(observacao.valor_bruto)
                        if observacao.valor_bruto is not None
                        else None
                    ),
                    "valor_normalizado": (
                        float(observacao.valor_normalizado)
                        if observacao.valor_normalizado is not None
                        else None
                    ),
                    "classificacao": observacao.classificacao,
                }
                for _, observacao in resultados
            ],
            "numero_no_ods": indicador.numero_no_ods,
        }


def consultar_comparacao_territorial(tipo, selecionados, ods_numero):
    resultados = []

    with SessionLocal() as db:
        edicao_atual = obter_ultima_edicao_ods(db)

        for selecionado in selecionados:
            if tipo == "estados":
                estado = db.execute(
                    select(Estado).where(Estado.uf == selecionado)
                ).scalar_one_or_none()

                if estado is None:
                    continue

                nome = estado.nome
                ufs = [estado.uf]
                chave = estado.uf

            elif tipo == "regioes":
                ufs = REGIOES.get(selecionado)

                if not ufs:
                    continue

                nome = selecionado
                chave = selecionado

            else:
                continue

            consulta_ods = (
                select(
                    ODS.numero,
                    func.avg(PontuacaoODS.pontuacao),
                    func.count(func.distinct(PontuacaoODS.municipio_id)),
                )
                .join(
                    PontuacaoODS,
                    PontuacaoODS.ods_id == ODS.id,
                )
                .join(
                    Municipio,
                    Municipio.id == PontuacaoODS.municipio_id,
                )
                .join(
                    Estado,
                    Estado.id == Municipio.estado_id,
                )
                .where(
                    Estado.uf.in_(ufs),
                    PontuacaoODS.edicao == edicao_atual,
                )
                .group_by(ODS.numero)
                .order_by(ODS.numero)
            )

            pontuacoes = {
                numero: {
                    "media": float(media) if media is not None else None,
                    "quantidade": quantidade,
                }
                for numero, media, quantidade
                in db.execute(consulta_ods).all()
            }

            consulta_indicadores = (
                select(
                    Indicador.codigo,
                    Indicador.nome,
                    Indicador.unidade_medida,
                    ObservacaoIndicador.ano_referencia,
                    func.avg(ObservacaoIndicador.valor_normalizado),
                    func.count(
                        func.distinct(ObservacaoIndicador.municipio_id)
                    ),
                )
                .join(
                    ObservacaoIndicador,
                    ObservacaoIndicador.indicador_id == Indicador.id,
                )
                .join(
                    Municipio,
                    Municipio.id == ObservacaoIndicador.municipio_id,
                )
                .join(
                    Estado,
                    Estado.id == Municipio.estado_id,
                )
                .where(
                    Estado.uf.in_(ufs),
                    Indicador.numero_no_ods == ods_numero,
                )
                .group_by(
                    Indicador.id,
                    Indicador.codigo,
                    Indicador.nome,
                    Indicador.unidade_medida,
                    ObservacaoIndicador.ano_referencia,
                )
                .order_by(
                    Indicador.nome,
                    ObservacaoIndicador.ano_referencia,
                )
            )

            indicadores = [
                {
                    "codigo": codigo,
                    "nome": nome_indicador,
                    "unidade": unidade,
                    "ano": ano,
                    "valor": float(media) if media is not None else None,
                    "municipios_considerados": quantidade,
                }
                for (
                    codigo,
                    nome_indicador,
                    unidade,
                    ano,
                    media,
                    quantidade,
                ) in db.execute(consulta_indicadores).all()
            ]

            resultados.append({
                "chave": chave,
                "nome": nome,
                "pontuacoes": pontuacoes,
                "indicadores": indicadores,
                "edicao_ods": edicao_atual,
            })

    return resultados


def consultar_comparacao_integrada(selecionados, ods_numero):
    """
    Compara municípios, estados e regiões em uma única consulta.

    Os valores de estados e regiões são médias calculadas a partir
    dos municípios que possuem dados disponíveis.
    """
    resultados = []

    with SessionLocal() as db:
        edicao_atual = obter_ultima_edicao_ods(db)

        for selecionado in selecionados:
            partes = selecionado.split(":", 1)

            if len(partes) != 2:
                continue

            tipo, chave = partes

            consulta_municipios = (
                select(Municipio, Estado)
                .join(Estado, Municipio.estado_id == Estado.id)
            )

            if tipo == "municipio":
                municipio_id = int(chave)

                consulta_municipios = consulta_municipios.where(
                    Municipio.id == municipio_id
                )

                encontrados = db.execute(
                    consulta_municipios
                ).all()

                if not encontrados:
                    continue

                nome = encontrados[0][0].nome
                identificacao = encontrados[0][1].uf

            elif tipo == "estado":
                estado = db.execute(
                    select(Estado).where(Estado.uf == chave)
                ).scalar_one_or_none()

                if estado is None:
                    continue

                consulta_municipios = consulta_municipios.where(
                    Estado.uf == chave
                )

                encontrados = db.execute(
                    consulta_municipios
                ).all()

                nome = estado.nome
                identificacao = estado.uf

            elif tipo == "regiao":
                ufs = REGIOES.get(chave)

                if not ufs:
                    continue

                consulta_municipios = consulta_municipios.where(
                    Estado.uf.in_(ufs)
                )

                encontrados = db.execute(
                    consulta_municipios
                ).all()

                nome = chave
                identificacao = "Região"

            else:
                continue

            municipios_ids = [
                municipio.id
                for municipio, estado in encontrados
            ]

            if not municipios_ids:
                continue

            # Pontuação geral dos municípios
            consulta_geral = (
                select(
                    func.avg(PontuacaoMunicipal.pontuacao_geral),
                    func.count(PontuacaoMunicipal.id),
                )
                .where(
                    PontuacaoMunicipal.municipio_id.in_(municipios_ids)
                )
            )

            media_geral, quantidade_geral = db.execute(
                consulta_geral
            ).one()

            # Pontuação dos 17 ODS
            consulta_ods = (
                select(
                    ODS.numero,
                    func.avg(PontuacaoODS.pontuacao),
                    func.count(
                        func.distinct(PontuacaoODS.municipio_id)
                    ),
                )
                .join(
                    PontuacaoODS,
                    PontuacaoODS.ods_id == ODS.id,
                )
                .where(
                    PontuacaoODS.municipio_id.in_(municipios_ids),
                    PontuacaoODS.edicao == edicao_atual,
                )
                .group_by(ODS.numero)
                .order_by(ODS.numero)
            )

            pontuacoes = {
                numero: {
                    "media": float(media) if media is not None else None,
                    "quantidade": quantidade,
                }
                for numero, media, quantidade
                in db.execute(consulta_ods).all()
            }

            # Indicadores do ODS selecionado
            consulta_indicadores = (
                select(
                    Indicador.codigo,
                    Indicador.nome,
                    Indicador.unidade_medida,
                    ObservacaoIndicador.ano_referencia,
                    func.avg(ObservacaoIndicador.valor_normalizado),
                    func.count(
                        func.distinct(ObservacaoIndicador.municipio_id)
                    ),
                )
                .join(
                    ObservacaoIndicador,
                    ObservacaoIndicador.indicador_id == Indicador.id,
                )
                .where(
                    ObservacaoIndicador.municipio_id.in_(municipios_ids),
                    Indicador.numero_no_ods == ods_numero,
                )
                .group_by(
                    Indicador.id,
                    Indicador.codigo,
                    Indicador.nome,
                    Indicador.unidade_medida,
                    ObservacaoIndicador.ano_referencia,
                )
                .order_by(
                    Indicador.nome,
                    ObservacaoIndicador.ano_referencia,
                )
            )

            indicadores = [
                {
                    "codigo": codigo,
                    "nome": nome_indicador,
                    "unidade": unidade,
                    "ano": ano,
                    "valor": float(media) if media is not None else None,
                    "quantidade": quantidade,
                }
                for (
                    codigo,
                    nome_indicador,
                    unidade,
                    ano,
                    media,
                    quantidade,
                ) in db.execute(consulta_indicadores).all()
            ]

            resultados.append({
                "chave": selecionado,
                "tipo": tipo,
                "nome": nome,
                "identificacao": identificacao,
                "quantidade_municipios": len(municipios_ids),
                "pontuacao_geral": (
                    float(media_geral)
                    if media_geral is not None else None
                ),
                "municipios_com_pontuacao_geral": quantidade_geral,
                "pontuacoes": pontuacoes,
                "indicadores": indicadores,
                "edicao_ods": edicao_atual,
            })

    return resultados
