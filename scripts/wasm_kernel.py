#!/usr/bin/env python3
"""Self-contained mini WASM kernel compiler.

Compiles a small arithmetic DSL (JSON) into a valid WebAssembly binary module
whose f64 kernels are exported for use from TypeScript/JavaScript.

Zero dependencies, no Rust toolchain, no network required.

Usage:
  python wasm_kernel.py --example > kernels.json
  python wasm_kernel.py kernels.json -o public/kernels.wasm
  python wasm_kernel.py kernels.json -o public/kernels.wasm --gen-ts src/wasm/kernels.ts
  python wasm_kernel.py --selftest
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# LEB128
# ---------------------------------------------------------------------------

def uleb(n: int) -> bytes:
    if n < 0:
        raise ValueError("uleb: negative value")
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)

# ---------------------------------------------------------------------------
# Lexer / Pratt parser for the expression DSL
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(
    r"(?P<num>(?:\d+\.\d*|\.\d+|\d+))"
    r"|(?P<ident>[A-Za-z_][A-Za-z_0-9]*)"
    r"|(?P<op>\*\*|\^|[+\-*/(),])"
)

_PRECEDENCE = {"+": 10, "-": 10, "*": 20, "/": 20, "^": 30}


def tokenize(text: str):
    tokens = []
    i = 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        m = _TOKEN_RE.match(text, i)
        if not m:
            raise ValueError(f"unexpected character at offset {i}: {text[i]!r}")
        i = m.end()
        kind = m.lastgroup
        value = m.group(kind)
        if kind == "num":
            tokens.append(("num", float(value)))
        elif kind == "ident":
            tokens.append(("ident", value))
        else:
            tokens.append(("op", "^" if value == "**" else value))
    tokens.append(("eof", None))
    return tokens


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def take(self):
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def expect(self, symbol: str):
        token = self.take()
        if token[0] != "op" or token[1] != symbol:
            raise ValueError(f"expected {symbol!r}, got {token[1]!r}")

    def parse(self):
        node = self.expr(0)
        if self.peek()[0] != "eof":
            raise ValueError(f"trailing token {self.peek()[1]!r}")
        return node

    def expr(self, min_prec: int):
        lhs = self.prefix()
        while True:
            kind, value = self.peek()
            if kind != "op" or value not in _PRECEDENCE:
                break
            prec = _PRECEDENCE[value]
            if prec < min_prec:
                break
            self.take()
            # '^' is right-associative; other operators are left-associative.
            rhs = self.expr(prec if value == "^" else prec + 1)
            lhs = ("bin", value, lhs, rhs)
        return lhs

    def prefix(self):
        kind, value = self.take()
        if kind == "num":
            return ("num", value)
        if kind == "ident":
            if self.peek() == ("op", "("):
                self.take()
                args = []
                if self.peek() != ("op", ")"):
                    while True:
                        args.append(self.expr(0))
                        if self.peek() == ("op", ","):
                            self.take()
                            continue
                        break
                self.expect(")")
                return ("call", value, args)
            return ("var", value)
        if kind == "op" and value == "-":
            return ("neg", self.expr(25))
        if kind == "op" and value == "(":
            node = self.expr(0)
            self.expect(")")
            return node
        raise ValueError(f"unexpected token {value!r}")

# ---------------------------------------------------------------------------
# WASM code emitter (f64 only)
# ---------------------------------------------------------------------------

# name -> (arity, opcode)
_BUILTINS = {
    "sqrt": (1, 0x9F),   # f64.sqrt
    "abs":  (1, 0x99),   # f64.abs
    "neg":  (1, 0x9A),   # f64.neg
    "min":  (2, 0xA4),   # f64.min
    "max":  (2, 0xA5),   # f64.max
}

_BIN_OPS = {"+": 0xA0, "-": 0xA1, "*": 0xA2, "/": 0xA3}  # f64.add/sub/mul/div


class Emitter:
    def __init__(self, params):
        self.locals = {name: i for i, name in enumerate(params)}
        self.code = bytearray()

    def f64_const(self, value: float):
        self.code.append(0x44)               # f64.const
        self.code.extend(struct.pack("<d", value))

    def local_get(self, name: str):
        if name not in self.locals:
            raise ValueError(
                f"unknown variable {name!r}; available: {', '.join(self.locals) or '(none)'}"
            )
        self.code.append(0x20)               # local.get
        self.code.extend(uleb(self.locals[name]))

    def emit(self, node):
        kind = node[0]
        if kind == "num":
            self.f64_const(node[1])
        elif kind == "var":
            self.local_get(node[1])
        elif kind == "neg":
            self.emit(node[1])
            self.code.append(0x9A)           # f64.neg
        elif kind == "bin":
            op = node[1]
            if op == "^":
                self.emit_power(node[2], node[3])
            else:
                self.emit(node[2])
                self.emit(node[3])
                self.code.append(_BIN_OPS[op])
        elif kind == "call":
            name = node[1]
            if name not in _BUILTINS:
                raise ValueError(
                    f"unknown function {name!r}; available: {', '.join(_BUILTINS)}"
                )
            arity, opcode = _BUILTINS[name]
            if len(node[2]) != arity:
                raise ValueError(f"{name} expects {arity} argument(s), got {len(node[2])}")
            for arg in node[2]:
                self.emit(arg)
            self.code.append(opcode)
        else:
            raise ValueError(f"unknown AST node {kind!r}")

    def emit_power(self, base, exponent):
        if exponent[0] != "num" or exponent[1] != int(exponent[1]) or exponent[1] < 0:
            raise ValueError("exponent '^' must be a non-negative integer constant")
        n = int(exponent[1])
        if n == 0:
            self.f64_const(1.0)
            return
        if n == 1:
            self.emit(base)
            return
        self.emit(base)
        for _ in range(n - 1):
            self.emit(base)
            self.code.append(0xA2)           # f64.mul


def _section(section_id: int, payload) -> bytes:
    payload = bytes(payload)
    return bytes([section_id]) + uleb(len(payload)) + payload


def compile_kernels(kernels) -> bytes:
    """Compile a list of kernel specs into a complete WASM binary module."""
    if not isinstance(kernels, list) or not kernels:
        raise ValueError("spec must contain a non-empty 'kernels' list")

    type_sec, func_sec, export_sec, code_sec = bytearray(), bytearray(), bytearray(), bytearray()
    count = len(kernels)
    for section in (type_sec, func_sec, export_sec, code_sec):
        section.extend(uleb(count))

    for index, kernel in enumerate(kernels):
        name = kernel.get("name")
        params = kernel.get("params", [])
        expr = kernel.get("expr")
        if not isinstance(name, str) or not name:
            raise ValueError(f"kernel #{index}: missing name")
        if not isinstance(params, list) or not all(isinstance(p, str) for p in params):
            raise ValueError(f"kernel {name}: params must be a list of strings")
        if len(set(params)) != len(params):
            raise ValueError(f"kernel {name}: duplicate parameter names")
        if not isinstance(expr, str) or not expr.strip():
            raise ValueError(f"kernel {name}: missing expr")

        # type: (f64, ...) -> f64
        type_sec.append(0x60)
        type_sec.extend(uleb(len(params)))
        for _ in params:
            type_sec.append(0x7C)            # f64
        type_sec.extend(uleb(1))
        type_sec.append(0x7C)                # f64 result

        func_sec.extend(uleb(index))         # type index == function index

        name_bytes = name.encode("utf-8")
        export_sec.extend(uleb(len(name_bytes)))
        export_sec.extend(name_bytes)
        export_sec.append(0x00)              # export kind: function
        export_sec.extend(uleb(index))

        ast = Parser(tokenize(expr)).parse()
        emitter = Emitter(params)
        emitter.emit(ast)
        body = bytearray()
        body.extend(uleb(0))                 # zero local declarations
        body.extend(emitter.code)
        body.append(0x0B)                    # end
        code_sec.extend(uleb(len(body)))
        code_sec.extend(body)

    module = bytearray(b"\x00asm\x01\x00\x00\x00")
    module.extend(_section(1, type_sec))
    module.extend(_section(3, func_sec))
    module.extend(_section(7, export_sec))
    module.extend(_section(10, code_sec))
    return bytes(module)


def generate_ts(kernels, wasm_url: str = "/kernels.wasm") -> str:
    """Generate a typed TypeScript loader with one wrapper per kernel."""
    lines = [
        "// Generated by wasm_kernel.py -- do not edit by hand.",
        "type Exports = Record<string, (...args: number[]) => number>;",
        "",
        "let instance: WebAssembly.Instance | null = null;",
        "",
        f"export async function initKernels(url: string = {json.dumps(wasm_url)}): Promise<Exports> {{",
        "  if (instance) return instance.exports as Exports;",
        "  const response = await fetch(url);",
        "  if (!response.ok) throw new Error(`WASM fetch failed: ${response.status}`);",
        "  const bytes = await response.arrayBuffer();",
        "  const mod = await WebAssembly.compile(bytes);",
        "  instance = await WebAssembly.instantiate(mod, {});",
        "  return instance.exports as Exports;",
        "}",
        "",
    ]
    names = []
    for kernel in kernels:
        name = kernel.get("name", "")
        params = kernel.get("params", [])
        names.append(name)
        safe = re.sub(r"[^A-Za-z0-9_]", "_", name)
        args = ", ".join(f"{p}: number" for p in params)
        lines.append(f"export async function {safe}({args}): Promise<number> {{")
        lines.append("  const exports = await initKernels();")
        call_args = ", ".join(params)
        lines.append(f"  return (exports[{json.dumps(name)}] as (...a: number[]) => number)({call_args});")
        lines.append("}")
        lines.append("")
    lines.append(f"export const KERNEL_NAMES = {json.dumps(names)} as const;")
    lines.append("")
    return "\n".join(lines)


EXAMPLE_SPEC = {
    "kernels": [
        {"name": "axpy", "params": ["a", "x", "y"], "expr": "a*x + y"},
        {"name": "norm2", "params": ["x", "y"], "expr": "sqrt(x^2 + y^2)"},
        {"name": "clamped", "params": ["v", "lo", "hi"], "expr": "max(lo, min(hi, v))"},
    ]
}


def selftest() -> int:
    spec = EXAMPLE_SPEC
    wasm = compile_kernels(spec["kernels"])
    if wasm[:8] != b"\x00asm\x01\x00\x00\x00":
        print("FAIL: bad WASM header", file=sys.stderr)
        return 1
    if not hasattr(sys.modules.get("__main__"), "__name__"):
        return 1
    try:
        instance = __import__("wasmtime")  # noqa: F401
        print("note: wasmtime available, runtime verification skipped in selftest")
    except ImportError:
        print("note: no Python WASM runtime installed; structural check only")
    # Structural: verify each section id is recognized and sizes line up.
    offset = 8
    seen = []
    while offset < len(wasm):
        sid = wasm[offset]
        offset += 1
        size = 0
        shift = 0
        while True:
            b = wasm[offset]
            offset += 1
            size |= (b & 0x7F) << shift
            if not b & 0x80:
                break
            shift += 7
        seen.append(sid)
        offset += size
    if offset != len(wasm) or seen != [1, 3, 7, 10]:
        print(f"FAIL: section layout {seen}, offset {offset}/{len(wasm)}", file=sys.stderr)
        return 1
    ts = generate_ts(spec["kernels"])
    for token in ("export async function axpy", "export async function norm2", "KERNEL_NAMES"):
        if token not in ts:
            print(f"FAIL: TS glue missing {token}", file=sys.stderr)
            return 1
    print(f"PASS: {len(spec['kernels'])} kernels, {len(wasm)}-byte WASM module, TS glue OK")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Compile an arithmetic DSL into WASM kernels.")
    parser.add_argument("spec", nargs="?", help="JSON spec file (use - to read stdin)")
    parser.add_argument("-o", "--output", help="output .wasm path")
    parser.add_argument("--gen-ts", metavar="PATH", help="also generate a typed TS loader here")
    parser.add_argument("--wasm-url", default="/kernels.wasm",
                        help="WASM URL embedded in generated TS (default: /kernels.wasm, "
                             "matching Vite public/. On MSYS/Git Bash use //kernels.wasm "
                             "to avoid path mangling.)")
    parser.add_argument("--example", action="store_true", help="print an example spec and exit")
    parser.add_argument("--selftest", action="store_true", help="run built-in structural self-test")
    args = parser.parse_args(argv)

    if args.example:
        print(json.dumps(EXAMPLE_SPEC, indent=2, ensure_ascii=False))
        return 0
    if args.selftest:
        return selftest()

    if not args.spec:
        parser.error("spec is required (or use --example / --selftest)")

    try:
        if args.spec == "-":
            spec = json.load(sys.stdin)
        else:
            spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        kernels = spec["kernels"] if isinstance(spec, dict) else spec
        wasm = compile_kernels(kernels)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ERROR: compile failed: {exc}", file=sys.stderr)
        return 2

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(wasm)
        print(f"OK: wrote {out} ({len(wasm)} bytes)")
    else:
        sys.stdout.buffer.write(wasm)
        print(f"OK: wrote {len(wasm)} bytes to stdout", file=sys.stderr)

    if args.gen_ts:
        ts_path = Path(args.gen_ts)
        ts_path.parent.mkdir(parents=True, exist_ok=True)
        ts_path.write_text(generate_ts(kernels, args.wasm_url), encoding="utf-8")
        print(f"OK: wrote {ts_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
