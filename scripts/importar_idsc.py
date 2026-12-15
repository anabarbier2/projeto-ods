from __future__ import annotations

import math
import os
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from database.conexao import SessionLocal, criar_tabelas
from database.modelos import (
    Estado,
    FonteDados,
    Indicador,
    Importacao,
    Municipio,
    ODS,
    ObservacaoIndicador,
    PontuacaoMunicipal,
    PontuacaoODS,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
ARQUIVO_EXCEL = ROOT_DIR / os.getenv(
    "IDSC_FILE", "dados/Dados_IDSC-BR_2026.xlsx"
)

NOMES_ODS = {
    1: "Erradicação da pobreza",
    2: "Fome zero e agricultura sustentável",
    3: "Saúde e bem-estar",
    4: "Educação de qualidade",
    5: "Igualdade de gênero",
    6: "Água potável e saneamento",
    7: "Energia limpa e acessível",
    8: "Trabalho decente e crescimento econômico",
    9: "Indústria, inovação e infraestrutura",
    10: "Redução das desigualdades",
    11: "Cidades e comunidades sustentáveis",
    12: "Consumo e produção responsáveis",
    13: "Ação contra a mudança global do clima",
    14: "Vida na água",
    15: "Vida terrestre",
    16: "Paz, justiça e instituições eficazes",
    17: "Parcerias e meios de implementação",
}

ESTADOS = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá",
    "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
    "DF": "Distrito Federal", "ES": "Espírito Santo",
    "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
    "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
    "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul",
    "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina",
    "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins",
}


def nulo(valor):
    """Converte NaN/NaT em None para o banco."""
    if pd.isna(valor):
        return None
    return valor


def numero(valor):
    valor = nulo(valor)
    if valor is None:
        return None
    return float(valor)


def inteiro(valor):
    valor = nulo(valor)
    if valor is None:
        return None
    return int(valor)


def texto(valor):
    valor = nulo(valor)
    if valor is None:
        return None
    return str(valor).strip()


def converter_data_excel(valor):
    valor = nulo(valor)
    if valor is None:
        return None
    if isinstance(valor, (pd.Timestamp, datetime, date)):
        return valor.date() if isinstance(valor, (pd.Timestamp, datetime)) else valor
    if isinstance(valor, (int, float)):
        # Datas do Excel podem chegar como número serial.
        return (pd.Timestamp("1899-12-30") + pd.to_timedelta(float(valor), unit="D")).date()
    convertido = pd.to_datetime(valor, errors="coerce", dayfirst=True)
    return None if pd.isna(convertido) else convertido.date()


def obter_id(session, model, **filtros):
    return session.scalar(select(model.id).filter_by(**filtros))


def importar():
    if not ARQUIVO_EXCEL.exists():
        raise FileNotFoundError(
            f"Arquivo não encontrado: {ARQUIVO_EXCEL}\n"
            "Coloque o Excel na pasta dados/ ou ajuste IDSC_FILE no .env."
        )

    print(f"Lendo arquivo: {ARQUIVO_EXCEL}")
    livro = pd.read_excel(ARQUIVO_EXCEL, sheet_name="Livro de Códigos")
    dados = pd.read_excel(ARQUIVO_EXCEL, sheet_name="Todos os Dados")

    colunas_obrigatorias_livro = {"ODS", "n", "Arquivo", "Indicador"}
    colunas_obrigatorias_dados = {"COD_IBGE", "MUNICIPIO", "UF", "POPULACAO_2022"}

    if not colunas_obrigatorias_livro.issubset(livro.columns):
        raise ValueError("A planilha 'Livro de Códigos' não possui as colunas esperadas.")
    if not colunas_obrigatorias_dados.issubset(dados.columns):
        raise ValueError("A planilha 'Todos os Dados' não possui as colunas esperadas.")

    criar_tabelas()

    with SessionLocal() as session:
        # 1. Cadastra os 17 ODS.
        for numero_ods, nome in NOMES_ODS.items():
            registro = session.scalar(select(ODS).where(ODS.numero == numero_ods))
            if registro is None:
                session.add(ODS(numero=numero_ods, nome=nome))
            else:
                registro.nome = nome
        session.flush()

        ods_ids = {
            obj.numero: obj.id
            for obj in session.scalars(select(ODS)).all()
        }

        # 2. Cadastra os estados encontrados no próprio arquivo.
        ufs_arquivo = sorted(dados["UF"].dropna().astype(str).unique())
        for uf in ufs_arquivo:
            nome_estado = ESTADOS.get(uf, uf)
            estado = session.scalar(select(Estado).where(Estado.uf == uf))
            if estado is None:
                session.add(Estado(uf=uf, nome=nome_estado))
            else:
                estado.nome = nome_estado
        session.flush()

        estado_ids = {
            obj.uf: obj.id
            for obj in session.scalars(select(Estado)).all()
        }

        # 3. Registra a fonte IDSC.
        fonte = session.scalar(
            select(FonteDados).where(FonteDados.nome == "IDSC-BR 2026")
        )
        if fonte is None:
            fonte = FonteDados(
                nome="IDSC-BR 2026",
                instituicao="Instituto Cidades Sustentáveis",
                url="https://idsc.cidadessustentaveis.org.br/",
                tipo="Planilha Excel",
            )
            session.add(fonte)
            session.flush()

        # 4. Registra uma execução de importação.
        importacao = Importacao(
            fonte_id=fonte.id,
            arquivo=ARQUIVO_EXCEL.name,
            status="em_andamento",
        )
        session.add(importacao)
        session.flush()
        importacao_id = importacao.id
        # Persiste a fonte e o início da execução antes da importação pesada.
        session.commit()

        try:
            # 5. Cadastra os 100 indicadores conforme o Livro de Códigos.
            for _, linha in livro.iterrows():
                codigo = texto(linha["Arquivo"])
                numero_ods = inteiro(linha["ODS"])
                if not codigo or numero_ods not in ods_ids:
                    continue

                valores = {
                    "codigo": codigo,
                    "numero_no_ods": inteiro(linha.get("n")),
                    "ods_id": ods_ids[numero_ods],
                    "nome": texto(linha.get("Indicador")) or codigo,
                    "valor_alvo": numero(linha.get("Valor alvo")),
                    "limiar_verde": numero(linha.get("Limiar verde")),
                    "limiar_vermelho": numero(linha.get("Limiar vermelho")),
                    "limite_inferior": numero(linha.get("Limite inferior")),
                    "escala": texto(linha.get("Escala")),
                    "justificativa_valor_alvo": texto(linha.get("Justificativa_Valor_Alvo")),
                    "fonte_original": texto(linha.get("FONTE")),
                    "unidade_medida": texto(linha.get("Unidade de Medida")),
                    "descricao": texto(linha.get("Descrição")),
                    "metodo_calculo": texto(linha.get("Método de cálculo")),
                    "data_ultima_atualizacao": converter_data_excel(
                        linha.get("Data da última atualização")
                    ),
                    "nota_metodologica": texto(linha.get("Nota metodológica")),
                }

                indicador = session.scalar(
                    select(Indicador).where(Indicador.codigo == codigo)
                )
                if indicador is None:
                    session.add(Indicador(**valores))
                else:
                    for chave, valor in valores.items():
                        setattr(indicador, chave, valor)
            session.flush()

            indicador_ids = {
                obj.codigo: obj.id
                for obj in session.scalars(select(Indicador)).all()
            }

            # 6. Cadastra os 5.570 municípios.
            for _, linha in dados[
                ["COD_IBGE", "MUNICIPIO", "UF", "POPULACAO_2022"]
            ].iterrows():
                codigo_ibge = inteiro(linha["COD_IBGE"])
                uf = texto(linha["UF"])
                if codigo_ibge is None or uf not in estado_ids:
                    continue

                municipio = session.scalar(
                    select(Municipio).where(Municipio.codigo_ibge == codigo_ibge)
                )
                valores = {
                    "codigo_ibge": codigo_ibge,
                    "nome": texto(linha["MUNICIPIO"]),
                    "populacao_2022": inteiro(linha["POPULACAO_2022"]),
                    "estado_id": estado_ids[uf],
                }
                if municipio is None:
                    session.add(Municipio(**valores))
                else:
                    for chave, valor in valores.items():
                        setattr(municipio, chave, valor)
            session.flush()

            municipio_ids = {
                obj.codigo_ibge: obj.id
                for obj in session.scalars(select(Municipio)).all()
            }

            # 7. Pontuação geral municipal da edição 2026.
            pontuacoes_municipais = []
            for _, linha in dados.iterrows():
                codigo = inteiro(linha["COD_IBGE"])
                if codigo not in municipio_ids:
                    continue
                pontuacoes_municipais.append({
                    "municipio_id": municipio_ids[codigo],
                    "edicao": "2026",
                    "pontuacao_geral": numero(linha.get("IDSC-BR_2026")),
                    "nivel_desenvolvimento": texto(
                        linha.get("Nível de Desenvolvimento Sustentável")
                    ),
                    "classificacao": inteiro(linha.get("Classificação 2026")),
                    "valores_faltantes": inteiro(linha.get("Valores faltantes")),
                    "percentual_valores_faltantes": numero(
                        linha.get("Porcentagem valores faltantes")
                    ),
                })

            for inicio in range(0, len(pontuacoes_municipais), 100):
                lote = pontuacoes_municipais[inicio:inicio + 100]
                stmt = sqlite_insert(PontuacaoMunicipal).values(lote)
                stmt = stmt.on_conflict_do_update(
                    index_elements=["municipio_id", "edicao"],
                    set_={
                        "pontuacao_geral": stmt.excluded.pontuacao_geral,
                        "nivel_desenvolvimento": stmt.excluded.nivel_desenvolvimento,
                        "classificacao": stmt.excluded.classificacao,
                        "valores_faltantes": stmt.excluded.valores_faltantes,
                        "percentual_valores_faltantes":
                            stmt.excluded.percentual_valores_faltantes,
                    },
                )
                session.execute(stmt)

            # 8. Pontuações dos 17 ODS por município.
            pontuacoes_ods = []
            for _, linha in dados.iterrows():
                codigo = inteiro(linha["COD_IBGE"])
                if codigo not in municipio_ids:
                    continue
                for numero_ods in range(1, 18):
                    valor = numero(linha.get(f"ODS {numero_ods}"))
                    if valor is None:
                        continue
                    pontuacoes_ods.append({
                        "municipio_id": municipio_ids[codigo],
                        "ods_id": ods_ids[numero_ods],
                        "edicao": "2026",
                        "pontuacao": valor,
                    })

            for inicio in range(0, len(pontuacoes_ods), 100):
                lote = pontuacoes_ods[inicio:inicio + 100]
                stmt = sqlite_insert(PontuacaoODS).values(lote)
                stmt = stmt.on_conflict_do_update(
                    index_elements=["municipio_id", "ods_id", "edicao"],
                    set_={"pontuacao": stmt.excluded.pontuacao},
                )
                session.execute(stmt)

            # 9. Observações: ano + pontuação normalizada + painel.
            # O arquivo não contém o valor bruto de cada indicador.
            observacoes = []
            codigos_indicadores = livro["Arquivo"].dropna().astype(str).tolist()

            for codigo_indicador in codigos_indicadores:
                indicador_id = indicador_ids.get(codigo_indicador)
                if indicador_id is None:
                    continue

                coluna_ano = f"year_{codigo_indicador}"
                coluna_norm = f"Normalizado (0-100): {codigo_indicador}"
                coluna_painel = f"Painel: {codigo_indicador}"

                if coluna_ano not in dados.columns:
                    raise ValueError(f"Coluna de ano não encontrada: {coluna_ano}")
                if coluna_norm not in dados.columns:
                    raise ValueError(f"Coluna normalizada não encontrada: {coluna_norm}")
                if coluna_painel not in dados.columns:
                    raise ValueError(f"Coluna de painel não encontrada: {coluna_painel}")

                for _, linha in dados[
                    ["COD_IBGE", coluna_ano, coluna_norm, coluna_painel]
                ].iterrows():
                    codigo_municipio = inteiro(linha["COD_IBGE"])
                    municipio_id = municipio_ids.get(codigo_municipio)
                    ano = inteiro(linha[coluna_ano])
                    normalizado = numero(linha[coluna_norm])
                    painel = texto(linha[coluna_painel])

                    if municipio_id is None:
                        continue
                    if ano is None:
                        # Sem ano de referência, não criamos observação histórica.
                        continue
                    if normalizado is None and painel is None:
                        continue

                    observacoes.append({
                        "municipio_id": municipio_id,
                        "indicador_id": indicador_id,
                        "fonte_id": fonte.id,
                        "importacao_id": importacao.id,
                        "ano_referencia": ano,
                        "valor_bruto": None,
                        "valor_normalizado": normalizado,
                        "classificacao": painel,
                    })

            for inicio in range(0, len(observacoes), 100):
                lote = observacoes[inicio:inicio + 100]
                stmt = sqlite_insert(ObservacaoIndicador).values(lote)
                stmt = stmt.on_conflict_do_update(
                    index_elements=["municipio_id", "indicador_id", "fonte_id", "ano_referencia"],
                    set_={
                        "importacao_id": stmt.excluded.importacao_id,
                        "valor_normalizado": stmt.excluded.valor_normalizado,
                        "classificacao": stmt.excluded.classificacao,
                    },
                )
                session.execute(stmt)

            importacao.status = "concluida"
            importacao.mensagem = (
                f"Municípios lidos: {len(municipio_ids)}; "
                f"indicadores lidos: {len(indicador_ids)}; "
                f"observações processadas: {len(observacoes)}."
            )
            session.commit()

            print("\nIMPORTAÇÃO CONCLUÍDA!")
            print(f"Municípios cadastrados: {len(municipio_ids)}")
            print(f"Indicadores cadastrados: {len(indicador_ids)}")
            print(f"Pontuações ODS processadas: {len(pontuacoes_ods)}")
            print(f"Observações de indicadores processadas: {len(observacoes)}")
            print("Os valores brutos foram deixados como NULL porque não estão nesta planilha.")

        except Exception as erro:
            session.rollback()
            # Atualiza o registro de execução que já foi persistido.
            registro_importacao = session.get(Importacao, importacao_id)
            if registro_importacao is not None:
                registro_importacao.status = "erro"
                registro_importacao.mensagem = str(erro)[:4000]
                session.commit()
            raise


if __name__ == "__main__":
    importar()
