from flask import Flask, jsonify

app = Flask(__name__)


@app.get("/")
def home():
    return jsonify(
        application="flask-gitops-demo",
        message="Hello from Flask on KIND, deployed by Argo CD.",
        version="1.0.0",
    )


@app.get("/healthz")
def healthz():
    return jsonify(status="ok"), 200


@app.get("/readyz")
def readyz():
    return jsonify(status="ready"), 200
