
from flask import (
    Blueprint,
    render_template,
    request,
    abort,
    session,
    redirect,
    url_for,
)

from app.consultas import (
    REGIOES,
    listar_ods,
    listar_estados,
    buscar_municipios,
    consultar_dados_municipio,
    consultar_ods_capitais,
    consultar_ods_estados,
    consultar_regiao,
    consultar_estado,
)

rotas = Blueprint("rotas", __name__)


@rotas.route("/")
def inicio():
    return render_template(
        "index.html",
        ods=listar_ods(),
        estados=listar_estados(),
    )


@rotas.route("/buscar")
def buscar():
    tipo = request.args.get("tipo")

    if tipo == "municipio":
        nome = request.args.get("nome", "").strip()
        resultados = buscar_municipios(nome) if nome else []

        return render_template(
            "resultados.html",
            tipo="municipios",
            resultado=resultados,
            titulo="Municípios encontrados",
        )

    if tipo == "estado":
        uf = request.args.get("uf", "").upper()
        municipios = consultar_estado(uf)

        return render_template(
            "resultados.html",
            tipo="municipios_estado",
            resultado=municipios,
            titulo=f"Municípios de {uf}",
        )

    if tipo == "regiao":
        regiao = request.args.get("regiao", "")

        if regiao not in REGIOES:
            abort(404)

        ufs = REGIOES[regiao]
        estados = [
            estado for estado in listar_estados()
            if estado.uf in ufs
        ]

        return render_template(
            "resultados.html",
            tipo="estados",
            resultado=estados,
            titulo=f"Estados da região {regiao}",
        )

    if tipo == "ods":
        numero = request.args.get("ods", type=int)
        abrangencia = request.args.get("abrangencia")

        if numero is None or not 1 <= numero <= 17:
            abort(404)

        if abrangencia == "capitais":
            resultado = consultar_ods_capitais(numero)
        elif abrangencia == "estados":
            resultado = consultar_ods_estados(numero)
        else:
            resultado = []

        return render_template(
            "resultados.html",
            tipo="tabela",
            resultado=resultado,
            titulo=f"ODS {numero}",
        )

    abort(404)


@rotas.route("/estado/<uf>")
def pagina_estado(uf):
    uf = uf.upper()
    municipios = consultar_estado(uf)

    if not municipios:
        abort(404)

    return render_template(
        "resultados.html",
        tipo="municipios_estado",
        resultado=municipios,
        titulo=f"Municípios de {uf}",
    )


@rotas.route("/municipio/<int:municipio_id>")
def pagina_municipio(municipio_id):
    resultado = consultar_dados_municipio(municipio_id)

    if resultado is None:
        abort(404)

    return render_template(
        "municipio.html",
        municipio=resultado,
    )


@rotas.route("/municipio/<int:municipio_id>/ods/<int:numero>")
def pagina_municipio_ods(municipio_id, numero):
    if not 1 <= numero <= 17:
        abort(404)

    resultado = consultar_dados_municipio(municipio_id, numero)

    if resultado is None:
        abort(404)

    return render_template(
        "municipio_ods.html",
        municipio=resultado,
        numero_ods=numero,
    )


@rotas.route("/comparacao")
def pagina_comparacao():
    municipios_ids = session.get("municipios_comparacao", [])
    municipios = []

    for municipio_id in municipios_ids:
        dados = consultar_dados_municipio(municipio_id)

        if dados is not None:
            municipios.append(dados)

    ods_selecionado = request.args.get("ods", 1, type=int)

    if not 1 <= ods_selecionado <= 17:
        ods_selecionado = 1

    indicadores_dict = {}

    for municipio in municipios:
        for indicador in municipio["indicadores"]:
            if indicador["ods"] != ods_selecionado:
                continue

            codigo = indicador["codigo"]

            if codigo not in indicadores_dict:
                indicadores_dict[codigo] = {
                    "codigo": codigo,
                    "nome": indicador["nome"],
                    "unidade": indicador["unidade"],
                    "ano": indicador["ano"],
                    "valores": {},
                }

            indicadores_dict[codigo]["valores"][municipio["id"]] = (
                indicador["valor_normalizado"]
            )

    indicadores = sorted(
        indicadores_dict.values(),
        key=lambda item: item["nome"],
    )

    return render_template(
        "comparacao.html",
        municipios=municipios,
        indicadores=indicadores,
        ods_selecionado=ods_selecionado,
    )


@rotas.route(
    "/comparacao/adicionar/<int:municipio_id>",
    methods=["POST"],
)
def adicionar_comparacao(municipio_id):
    dados = consultar_dados_municipio(municipio_id)

    if dados is None:
        abort(404)

    municipios_ids = session.get("municipios_comparacao", [])

    if municipio_id not in municipios_ids:
        municipios_ids.append(municipio_id)

    session["municipios_comparacao"] = municipios_ids

    return redirect(
        url_for("rotas.pagina_municipio", municipio_id=municipio_id)
    )


@rotas.route(
    "/comparacao/remover/<int:municipio_id>",
    methods=["POST"],
)
def remover_comparacao(municipio_id):
    municipios_ids = session.get("municipios_comparacao", [])

    if municipio_id in municipios_ids:
        municipios_ids.remove(municipio_id)

    session["municipios_comparacao"] = municipios_ids

    return redirect(url_for("rotas.pagina_comparacao"))


@rotas.route("/comparacao/limpar", methods=["POST"])
def limpar_comparacao():
    session.pop("municipios_comparacao", None)

    return redirect(url_for("rotas.pagina_comparacao"))
