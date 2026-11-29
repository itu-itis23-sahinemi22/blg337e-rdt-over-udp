# BLG 337E Project 1: sender, receiver and emulator.
#
#   make          build bin/sender, bin/receiver, bin/emulator
#   make test     build and run every tests/*.c
#   make smoke    end-to-end smoke test: the real sender and receiver over loopback
#   make diagrams render docs/diagrams/*.dot to PNG (needs Graphviz: apt install graphviz)
#   make spec     docs/protocol-specification.pdf from docs/protocol.md + docs/interfaces.md (needs pandoc, xelatex)
#   make report   report/technical-report.pdf from report/NN-*.md and the plots in runs/ (needs pandoc, xelatex)
#   make clean    remove build/ and bin/
#
# Extra flags can be passed without losing the required ones, e.g.
#   make CFLAGS="-O0 -g -Werror"

CFLAGS ?= -O2 -g

BASE_CFLAGS   := -std=c11 -Wall -Wextra
BASE_CPPFLAGS := -D_POSIX_C_SOURCE=200809L -Isrc/common -MMD -MP

BUILD := build
BIN   := bin

PROGRAMS   := sender receiver emulator
BINARIES   := $(addprefix $(BIN)/,$(PROGRAMS))

# Shared code: every .c in src/common is linked into all programs and tests.
COMMON_SRC := $(wildcard src/common/*.c)
COMMON_OBJ := $(COMMON_SRC:src/%.c=$(BUILD)/%.o)

# Tests: every tests/<name>.c becomes its own executable.
TEST_SRC   := $(wildcard tests/*.c)
TEST_BIN   := $(TEST_SRC:tests/%.c=$(BUILD)/tests/%)

COMPILE = $(CC) $(BASE_CPPFLAGS) $(CPPFLAGS) $(BASE_CFLAGS) $(CFLAGS)

.PHONY: all test smoke diagrams spec report clean
.SECONDARY:

all: $(BINARIES)

$(BIN)/%: $(BUILD)/%.o $(COMMON_OBJ)
	@mkdir -p $(@D)
	$(CC) $(LDFLAGS) -o $@ $^ $(LDLIBS)

$(BUILD)/%.o: src/%.c
	@mkdir -p $(@D)
	$(COMPILE) -c -o $@ $<

# The .d file adds headers to $^, so only the .c and .o files are passed to the compiler.
$(BUILD)/tests/%: tests/%.c $(COMMON_OBJ)
	@mkdir -p $(@D)
	$(COMPILE) $(LDFLAGS) -o $@ $(filter %.c %.o,$^) $(LDLIBS)

test: $(TEST_BIN)
	@if [ -z "$(TEST_BIN)" ]; then echo "no tests yet"; fi
	@for t in $(TEST_BIN); do echo "== $$t"; ./$$t || exit 1; done

smoke: $(BIN)/sender $(BIN)/receiver
	@bash tests/smoke.sh

# the state-machine diagrams of docs/protocol.md section 9; the PNGs are committed
DIAGRAMS := $(patsubst %.dot,%.png,$(wildcard docs/diagrams/*.dot))

diagrams: $(DIAGRAMS)

docs/diagrams/%.png: docs/diagrams/%.dot
	dot -Tpng -Gdpi=300 -o $@ $<

# the protocol specification as one PDF: the reasons (protocol.md) and the byte-level contract
# (interfaces.md), with the state-machine diagrams
SPEC_PDF := docs/protocol-specification.pdf
PDF_FLAGS := --pdf-engine=xelatex --toc -V geometry:margin=2.2cm -V fontsize=10pt \
	-V mainfont="DejaVu Serif" -V sansfont="DejaVu Sans" -V monofont="DejaVu Sans Mono" \
	-V mathfont="DejaVu Math TeX Gyre" --include-in-header=docs/pdf-header.tex

spec: $(SPEC_PDF)

$(SPEC_PDF): docs/protocol.md docs/interfaces.md docs/pdf-header.tex $(DIAGRAMS)
	pandoc docs/protocol.md docs/interfaces.md -o $@ $(PDF_FLAGS) --resource-path=docs \
		-M title="BLG 337E Project 1: Protocol Specification" \
		-M subtitle="Reliable data transfer over UDP: Stop-and-Wait, Go-Back-N, Selective Repeat" \
		-M author="Emir Şahin (150220072)" -M author="Yakup Mete Mağden (150240082)"

# the technical report as one PDF: the sections in order, with the plots of runs/*/plots
REPORT_PDF := report/technical-report.pdf
REPORT_MD := $(sort $(wildcard report/[0-9][0-9]-*.md))

report: $(REPORT_PDF)

$(REPORT_PDF): $(REPORT_MD) report/pdf-header.tex docs/pdf-header.tex
	pandoc $(REPORT_MD) -o $@ $(PDF_FLAGS) --include-in-header=report/pdf-header.tex 		--toc-depth=2 --resource-path=report 		-M title="BLG 337E Project 1: Technical Report" 		-M subtitle="Reliable data transfer over UDP: Stop-and-Wait, Go-Back-N, Selective Repeat" 		-M author="Emir Şahin (150220072)" -M author="Yakup Mete Mağden (150240082)"

clean:
	rm -rf $(BUILD) $(BIN)

-include $(wildcard $(BUILD)/*.d $(BUILD)/*/*.d)
