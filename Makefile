export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
data:
	python -m scripts.build
	python -m scripts.publish
test:
	python -m pytest -q --cov=src --cov-report=term-missing --cov-fail-under=80
lint:
	ruff check src pages tests scripts app.py
	black --check src pages tests scripts app.py
run:
	streamlit run app.py
screenshots:
	python -m scripts.screenshots
.PHONY: data test lint run screenshots
