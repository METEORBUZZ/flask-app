# Flask GitOps Demo Application

Yeh chhoti Flask service Docker container mein run hoti hai. Is repo ka Docker
image developer manually build aur Docker Hub par push karta hai. `flask-gitops`
repo mein Kubernetes Deployment YAML update karne par Argo CD deployment karta
hai; image build ya push karne wala koi CI pipeline nahi hai.

## Application aur endpoints

`app.py` root `/` par app name, message aur version JSON mein return karta hai.
Kubernetes probes ke liye `/healthz` aur `/readyz` HTTP 200 dete hain.

## Dependencies

`requirements.txt` Flask aur Gunicorn versions pin karta hai:

```text
Flask==3.1.0
gunicorn==23.0.0
```

Local run (Python 3.12 recommended):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
gunicorn --workers 2 --bind 0.0.0.0:5000 app:app
```

Doosre terminal mein:

```bash
curl -i http://127.0.0.1:5000/
curl -i http://127.0.0.1:5000/healthz
curl -i http://127.0.0.1:5000/readyz
```

Root JSON dega; dono probe endpoints `200 OK` return karenge.

## Dockerfile

`Dockerfile` Python 3.12 slim base use karta hai, dependencies install karke
Gunicorn start karta hai. Container non-root UID `10001` par run hota hai;
Docker image ka `/app` code non-root user ke owned hai. Gunicorn temporary
files `/dev/shm` mein rakhta hai, jo Kubernetes read-only root filesystem ke
saath compatible hai. `.dockerignore` virtualenv, Git aur cache ko build
context se hata deta hai.

## Manual Docker build, run, aur push

Docker Hub username `pramodtopzz` ka public `flask-gitops-demo` repo use
karein. Is folder mein local image build aur test karein:

```bash
docker build --pull -t flask-gitops-demo:1.0.0 .
docker run --rm -d --name flask-demo -p 127.0.0.1:5000:5000 flask-gitops-demo:1.0.0
curl -fsS http://127.0.0.1:5000/healthz
curl -fsS http://127.0.0.1:5000/
docker rm -f flask-demo
docker login --username pramodtopzz
docker buildx build --platform linux/amd64,linux/arm64 \
  --tag docker.io/pramodtopzz/flask-gitops-demo:1.0.0 --push .
```

Expected health response `{"status":"ok"}`. Login ke waqt Docker password ya
access token prompt karega. Buildx manual command EC2 amd64 aur arm64 dono
architectures ke liye image publish karta hai. Credential ko source code,
command history, ya Git mein mat rakhein.

## GitOps update

Naya immutable image tag (example `1.0.1`) build aur push karne ke baad,
GitOps repo ke `kubernetes/flask-app/deployment.yaml` mein `image` field
update karein. Commit/push ke baad Argo CD YAML manifest ko automatically sync
karke Deployment rollout karega. `latest` ya existing tag overwrite karne se
bachhein; versioned tags rollback ko reliable banate hain.
