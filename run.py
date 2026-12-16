
import argparse

from sqlalchemy import text

from database.conexao import engine, criar_tabelas


def testar_conexao():
    with engine.connect() as conexao:
        resultado = conexao.execute(text("SELECT sqlite_version()")).scalar_one()
        print("Conexão com SQLite realizada com sucesso!")
        print(f"Versão do SQLite: {resultado}")
        print(f"Banco: {engine.url.database}")


def iniciar_servidor():
    from app import criar_app

    app = criar_app()
    app.run(debug=True)


def main():
    parser = argparse.ArgumentParser(
        description="Observatório ODS - primeira versão com dados do IDSC-BR 2026"
    )
    parser.add_argument(
        "acao",
        choices=["teste", "criar-tabelas", "importar", "servidor"],
        help="Ação que será executada",
    )
    args = parser.parse_args()

    if args.acao == "teste":
        testar_conexao()
    elif args.acao == "criar-tabelas":
        criar_tabelas()
        print("Tabelas criadas com sucesso!")
    elif args.acao == "importar":
        from scripts.importar_idsc import importar
        importar()
    elif args.acao == "servidor":
        iniciar_servidor()


if __name__ == "__main__":
    main()
