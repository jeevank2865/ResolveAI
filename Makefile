PYTHON ?= python3
.PHONY: bootstrap setup dev demo test datasets train evaluate index build health
setup:
	$(PYTHON) -m scripts.bootstrap --prepare-only
bootstrap:
	$(PYTHON) -m scripts.bootstrap
dev:
	$(PYTHON) server.py
demo: dev
test:
	$(PYTHON) -m unittest discover -v
datasets:
	$(PYTHON) -c "from ml.dataio import fetch;fetch('standard')"
train:
	$(PYTHON) -m ml.train
evaluate:
	$(PYTHON) -m rag.evaluate --output rag/evaluation.json
index:
	$(PYTHON) -m scripts.index
build:
	$(PYTHON) -m compileall -q backend ml rag scripts
	node --check frontend/app.js
health:
	$(PYTHON) -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8765/api/health').read().decode())"
