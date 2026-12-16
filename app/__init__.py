from flask import Flask


def criar_app():
    app = Flask(__name__)

    app.config["SECRET_KEY"] = "chave-local-desenvolvimento"

    from app.routes import rotas
    app.register_blueprint(rotas)

    return app