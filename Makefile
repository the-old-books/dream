PYTHON ?= python3
LATEXMK ?= latexmk
QPDF ?= qpdf
OPEN ?= xdg-open
TEXMFVAR ?= $(CURDIR)/build/texmf-var
export TEXMFVAR

PDF := build/dream.pdf
COMMENTARY_DIRS := $(wildcard com com/*/)
TEXT_INPUTS := $(wildcard scripts/*.py data/* zh/github-huangtuzhi/chapter-* en/bencraft/* com/*/*.tex) \
	$(COMMENTARY_DIRS) img/chapters

.PHONY: all pdf build-pdf data align tex validate check open open-pdf clean
all: build-pdf

build-pdf: build/.text
	@mkdir -p "$(TEXMFVAR)"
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

pdf: build-pdf
	$(OPEN) "$(PDF)"

open open-pdf: pdf

clean:
	rm -rf build
