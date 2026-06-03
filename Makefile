.PHONY: install run test lint clean docker-build

VENV = .venv
PYTHON = python
PIP = $(PYTHON) -m pip
STREAMLIT = $(PYTHON) -m streamlit
PYTEST = $(PYTHON) -m pytest

install:
	$(PIP) install -r requirements.txt

run:
	$(STREAMLIT) run app.py

test:
	$(PYTEST) tests/ -v --tb=short

test-quiet:
	$(PYTEST) tests/ -q

lint:
	$(PYTHON) -c "import ast; ast.parse(open('app.py').read()); print('app.py OK')"
	$(PYTHON) -c "import ast, pathlib; [ast.parse(p.read_text()) and print(f'{p.name} OK') for p in pathlib.Path('pdf_extracter').glob('*.py')]"

clean:
	rm -rf __pycache__
	rm -rf .pytest_cache
	rm -rf output/*.csv output/*.json output/*.xlsx
	rm -rf logs/*.log
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

docker-build:
	docker build -t pdf-extracter .

docker-run:
	docker run -p 8501:8501 -v $(PWD)/data:/app/data -v $(PWD)/output:/app/output pdf-extracter
