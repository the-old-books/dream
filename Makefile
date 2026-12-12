PYTHON ?= python3
LATEXMK ?= latexmk
QPDF ?= qpdf
OPEN ?= xdg-open
TEXMFVAR ?= $(CURDIR)/build/texmf-var
export TEXMFVAR

PDF := build/dream.pdf
COMMENTARY_DIRS := $(wildcard com com/*/)
TEXT_INPUTS := scripts/build.py $(wildcard data/* zh/github-huangtuzhi/chapter-* en/bencraft/* com/*/*.tex) \
	$(COMMENTARY_DIRS) img/chapters

PUBLISH_EBOOK ?= 1
BOOK_RELEASE_FALLBACK := src/logos-demos/bin/book-release
BOOK_RELEASE ?= $(or $(firstword $(wildcard $(ROOT)/src/thedynamiclinker/logos-demos/bin/book-release ../../thedynamiclinker/logos-demos/bin/book-release)),$(BOOK_RELEASE_FALLBACK))

.PHONY: all pdf build-pdf data align tex validate check open open-pdf clean dream-publish dream-ebook book-release-tool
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

book-release-tool:
	@if test "$(BOOK_RELEASE)" = "$(BOOK_RELEASE_FALLBACK)" && test ! -d src/logos-demos; then \
	    mkdir -p src && git clone --depth 1 --branch master https://github.com/logos-demos/logos-demos.git src/logos-demos; \
	fi
	@test -x "$(BOOK_RELEASE)" || { echo 'Set BOOK_RELEASE to the executable book-release helper.' >&2; exit 1; }

define build-dream-ebook
	(set -eu; work=$$(mktemp -d build/.dream-ebook.XXXXXX); \
	    trap 'rm -rf -- "$$work"' EXIT; \
	    $(PYTHON) scripts/ebook.py > "$$work/book.html"; \
	    "$(BOOK_RELEASE)" ebook "$$work/book.html" "$(1)" \
	        --resource-path=. --toc-depth=1 --split-level=1 \
	        --metadata="title:紅樓夢 · Dream of the Red Chamber" \
	        --metadata=lang:zh-Hant)
endef

dream-ebook: data book-release-tool
	@$(call build-dream-ebook,runtime/dream.epub)

dream-publish: build-pdf book-release-tool
	@mkdir -p runtime
	@set -eu; stage=$$(mktemp -d "runtime/.dream-publish.XXXXXX"); \
	    trap 'rm -rf -- "$$stage"' EXIT; \
	    "$(BOOK_RELEASE)" vectorize "$(PDF)" "$$stage/dream-vectorized.pdf"; \
	    if test "$(PUBLISH_EBOOK)" != 0; then \
	        $(call build-dream-ebook,$$stage/dream.epub); \
	        mv -f -- "$$stage/dream.epub" runtime/dream.epub; \
	    fi; \
	    mv -f -- "$$stage/dream-vectorized.pdf" runtime/dream-vectorized.pdf

clean:
	rm -rf build
