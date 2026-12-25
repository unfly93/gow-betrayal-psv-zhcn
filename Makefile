.DELETE_ON_ERROR:
# Convenience wrapper. The real PSP build rules live in psp/Makefile.
PSPDEV ?= $(HOME)/pspdev
export PATH := $(PSPDEV)/bin:$(PATH)

CXX ?= c++
PYTHON ?= python3

.PHONY: all build clean test

all: build

build:
	$(MAKE) -C psp -j4

clean:
	$(MAKE) -C psp clean
	rm -f psp/GamePsp.cpp psp/locale_strings.inc psp/*.d
	rm -rf psp/__pycache__

# Host-side checks. No PSP/Vita toolchain is required for these.
test:
	mkdir -p /tmp/gow-test-inc
	$(PYTHON) psp/gen_locales.py psp/locales.tsv psp/controls_psp.tsv /tmp/gow-test-inc/locale_strings.inc --zh psp/gow_zh_sample.tsv --glyphs psp/zh_glyphs_16.inc
	$(CXX) -std=c++17 -O2 -Wall -Wextra -fsanitize=undefined \
		-Isrc -Ipsp psp/test_blit.cpp src/gfx.cpp -o /tmp/gow-test-blit
	/tmp/gow-test-blit
	$(CXX) -std=c++17 -O2 -Wall -Wextra -fsanitize=undefined \
		-I/tmp/gow-test-inc -Isrc -Ipsp psp/test_locales.cpp psp/locale_psp.cpp psp/zh_psp.cpp src/gfx.cpp -o /tmp/gow-test-locales
	/tmp/gow-test-locales
