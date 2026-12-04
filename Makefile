PYTHON ?= python3
LATEXMK ?= latexmk
QPDF ?= qpdf
OPEN ?= xdg-open

PDF := build/dream.pdf
COMMENTARY_DIRS := $(wildcard com com/*/)
TEXT_INPUTS := $(wildcard scripts/*.py data/* zh/github-huangtuzhi/chapter-* en/bencraft/* com/*/*.tex) \
	$(COMMENTARY_DIRS) img/chapters

.PHONY: all pdf data align tex validate check open clean
all: pdf

pdf: build/.text
	$(LATEXMK) -lualatex -interaction=nonstopmode -halt-on-error -file-line-error -outdir=build/latex -jobname=dream master.tex
	@if test ! -s "$(PDF)" || test build/latex/dream.pdf -nt "$(PDF)"; then \
	  $(QPDF) --check build/latex/dream.pdf && \
	  cp build/latex/dream.pdf "$(PDF).tmp" && mv "$(PDF).tmp" "$(PDF)"; \
	fi

data align tex validate: build/.text

build/.text: $(TEXT_INPUTS)
	mkdir -p build
	$(PYTHON) scripts/build.py
	touch $@

check: build/.text
	$(PYTHON) -m pytest tests

open: pdf
	$(OPEN) "$(PDF)"

clean:
	rm -rf build
