.PHONY: install test smoke lint notebooks docker-smoke pilot full analyze clean

install:            ## editable install with every extra
	pip install -e ".[models,notebooks,dev]"

lint:
	ruff check src tests tools

test:               ## fast unit tests (CPU, no downloads)
	pytest -q -m "not slow"

smoke:              ## end-to-end with real garak + mock LLM (~3 min, CPU): proves the pipeline
	veriheal session --mock --profile smoke --runs-root runs --session smoke-local

notebooks:          ## regenerate notebooks/ from tools/build_notebooks.py
	python tools/build_notebooks.py

docker-smoke:
	docker build -t veriheal . && docker run --rm -v $(PWD)/runs:/app/runs veriheal

pilot:              ## needs a running Ollama with the target model pulled
	veriheal session --profile pilot --runs-root runs

full:
	veriheal session --profile full --runs-root runs

analyze:            ## make analyze SESSION=runs/full-YYYYMMDD-HHMM
	veriheal analyze --session-dir $(SESSION)

clean:
	rm -rf runs/smoke-local .pytest_cache .ruff_cache
