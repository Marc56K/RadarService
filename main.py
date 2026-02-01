import logging
from flask import Flask
from waitress import serve
from service import Context, Endpoints

def main():
    logging.basicConfig(level=logging.INFO, force=True)
    app = Flask(__name__)
    Endpoints.register(app, route_base = '/', init_argument = Context())
    serve(app, host="0.0.0.0", port=5100, threads=8)

if __name__ == "__main__":
    main()