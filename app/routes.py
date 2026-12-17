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
    consultar_historico_indicador,
    consultar_comparacao_territorial,
    consultar_comparacao_integrada,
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

        if not municipios:
            abort(404)

        return render_template(
            "resultados.html",
            tipo="municipios_estado",
            resultado=municipios,
            titulo=f"Municípios de {uf}",
            uf=uf,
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
            regiao=regiao,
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
        uf=uf,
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
    ods_selecionado = request.args.get("ods", 1, type=int)

    if not 1 <= ods_selecionado <= 17:
        ods_selecionado = 1

    selecionados = session.get("territorios_comparacao", [])

    comparacoes = consultar_comparacao_integrada(
        selecionados,
        ods_selecionado,
    )

    # Remove da sessão eventuais territórios inválidos.
    validos = [item["chave"] for item in comparacoes]
    session["territorios_comparacao"] = validos

    return render_template(
        "comparacao.html",
        comparacoes=comparacoes,
        ods_selecionado=ods_selecionado,
    )


@rotas.route(
    "/comparacao/territorio/adicionar",
    methods=["POST"],
)
def adicionar_territorio_integrado():
    tipo = request.form.get("tipo", "")
    chave = request.form.get("chave", "")

    selecionado = None

    if tipo == "municipio":
        try:
            municipio_id = int(chave)
        except (ValueError, TypeError):
            abort(404)

        dados = consultar_dados_municipio(municipio_id)

        if dados is None:
            abort(404)

        selecionado = f"municipio:{municipio_id}"

    elif tipo == "estado":
        uf = chave.upper()

        if not any(estado.uf == uf for estado in listar_estados()):
            abort(404)

        selecionado = f"estado:{uf}"

    elif tipo == "regiao":
        if chave not in REGIOES:
            abort(404)

        selecionado = f"regiao:{chave}"

    else:
        abort(404)

    selecionados = session.get("territorios_comparacao", [])

    if selecionado not in selecionados:
        if len(selecionados) >= 20:
            return redirect(url_for("rotas.pagina_comparacao"))

        selecionados.append(selecionado)

    session["territorios_comparacao"] = selecionados

    return redirect(url_for("rotas.pagina_comparacao"))


@rotas.route(
    "/comparacao/territorio/remover-integrado",
    methods=["POST"],
)
def remover_territorio_integrado():
    chave = request.form.get("chave", "")

    selecionados = session.get("territorios_comparacao", [])

    if chave in selecionados:
        selecionados.remove(chave)

    session["territorios_comparacao"] = selecionados

    return redirect(url_for("rotas.pagina_comparacao"))


@rotas.route("/comparacao/limpar-integrado", methods=["POST"])
def limpar_comparacao_integrada():
    session.pop("territorios_comparacao", None)

    return redirect(url_for("rotas.pagina_comparacao"))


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


@rotas.route(
    "/comparacao/territorio/estado/<uf>",
    methods=["POST"],
)
def adicionar_estado_comparacao(uf):
    uf = uf.upper()

    if not any(estado.uf == uf for estado in listar_estados()):
        abort(404)

    selecionados = session.get("estados_comparacao", [])

    if uf not in selecionados:
        selecionados.append(uf)

    session["estados_comparacao"] = selecionados[:10]

    return redirect(
        url_for("rotas.pagina_comparacao", tipo="estados")
    )


@rotas.route(
    "/comparacao/territorio/regiao/<regiao>",
    methods=["POST"],
)
def adicionar_regiao_comparacao(regiao):
    if regiao not in REGIOES:
        abort(404)

    selecionados = session.get("regioes_comparacao", [])

    if regiao not in selecionados:
        selecionados.append(regiao)

    session["regioes_comparacao"] = selecionados[:5]

    return redirect(
        url_for("rotas.pagina_comparacao", tipo="regioes")
    )


@rotas.route(
    "/comparacao/territorio/remover/<tipo>/<chave>",
    methods=["POST"],
)
def remover_territorio_comparacao(tipo, chave):
    if tipo == "estados":
        chave_sessao = "estados_comparacao"
    elif tipo == "regioes":
        chave_sessao = "regioes_comparacao"
    else:
        abort(404)

    selecionados = session.get(chave_sessao, [])

    if chave in selecionados:
        selecionados.remove(chave)

    session[chave_sessao] = selecionados

    return redirect(
        url_for("rotas.pagina_comparacao", tipo=tipo)
    )


@rotas.route("/comparacao/limpar-territorios", methods=["POST"])
def limpar_comparacao_territorios():
    session.pop("estados_comparacao", None)
    session.pop("regioes_comparacao", None)

    return redirect(
        url_for(
            "rotas.pagina_comparacao",
            tipo=request.form.get("tipo", "estados"),
        )
    )


@rotas.route(
    "/municipio/<int:municipio_id>/indicador/<int:indicador_id>"
)
def pagina_historico_indicador(municipio_id, indicador_id):
    municipio = consultar_dados_municipio(municipio_id)

    if municipio is None:
        abort(404)

    indicador = consultar_historico_indicador(
        indicador_id,
        municipio_id,
    )

    if indicador is None:
        abort(404)

    return render_template(
        "historico_indicador.html",
        municipio=municipio,
        indicador=indicador,
    )