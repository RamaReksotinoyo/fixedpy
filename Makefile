UNAME_S := $(shell uname -s)
UNAME_M := $(shell uname -m)

ifeq ($(UNAME_S),Darwin)
	LIB_NAME := libfixedpy.dylib
	ifeq ($(UNAME_M),arm64)
		ODIN_TARGET := -target:darwin_arm64
	else
		ODIN_TARGET := -target:darwin_amd64
	endif
else
	LIB_NAME := libfixedpy.so
	ODIN_TARGET :=
endif

OUT_PATH := fixedpy/_native/$(LIB_NAME)

.PHONY: build test-odin test-py test bench clean

build:
	@mkdir -p fixedpy/_native
	odin build . -build-mode:shared $(ODIN_TARGET) -o:speed -out:$(OUT_PATH)

test-odin:
	odin test .

test-py: build
	uv run pytest -v

test: test-odin test-py

bench: build
	uv run python benchmarks/bench_vs_decimal.py

clean:
	rm -rf fixedpy/_native/*.dylib fixedpy/_native/*.so fixedpy/_native/*.dll dist build .pytest_cache
