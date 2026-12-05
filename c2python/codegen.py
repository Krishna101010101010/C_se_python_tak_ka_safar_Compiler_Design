"""Python 3 code generator from a validated C AST."""

from __future__ import annotations

import re
from typing import Optional

from .ast_nodes import (
    ArrayDecl,
    AssignOp,
    BinaryOp,
    Block,
    BreakStmt,
    CallExpr,
    CaseClause,
    CastExpr,
    ContinueStmt,
    DoWhileStmt,
    Expr,
    ExprStmt,
    ForStmt,
    FuncDecl,
    Identifier,
    IfStmt,
    IndexExpr,
    InitList,
    Literal,
    MemberExpr,
    Node,
    Program,
    ReturnStmt,
    SizeofExpr,
    StructDecl,
    SwitchStmt,
    TernaryOp,
    TypedefDecl,
    TypeSpec,
    UnaryOp,
    VarDecl,
    WhileStmt,
)

MATH_FUNCS = {"sqrt", "pow", "sin", "cos", "tan", "floor", "ceil"}

TYPE_DEFAULTS: dict[str, str] = {
    "int": "0",
    "long": "0",
    "short": "0",
    "char": "0",
    "float": "0.0",
    "double": "0.0",
    "bool": "False",
}

PY_TYPE_HINTS: dict[str, str] = {
    "int": "int",
    "long": "int",
    "short": "int",
    "char": "str",
    "float": "float",
    "double": "float",
    "bool": "bool",
    "void": "None",
}

OP_PRECEDENCE: dict[str, int] = {
    "or": 1,
    "and": 2,
    "|": 3,
    "^": 4,
    "&": 5,
    "==": 6,
    "!=": 6,
    "<": 7,
    ">": 7,
    "<=": 7,
    ">=": 7,
    "<<": 8,
    ">>": 8,
    "+": 9,
    "-": 9,
    "*": 10,
    "/": 10,
    "//": 10,
    "%": 10,
}

SCANF_HELPER = '''def _c_scanf(fmt: str) -> list:
    tokens = []
    if not hasattr(_c_scanf, "_buf"):
        _c_scanf._buf = []
    specs = [m.group(0) for m in __import__("re").finditer(r"%[diufcs]|%l[df]", fmt)]
    while len(_c_scanf._buf) < len(specs):
        line = input()
        _c_scanf._buf.extend(line.split())
    for sp in specs:
        raw = _c_scanf._buf.pop(0)
        if sp in ("%d", "%i", "%u", "%ld"):
            tokens.append(int(raw))
        elif sp in ("%f", "%lf"):
            tokens.append(float(raw))
        elif sp == "%c":
            tokens.append(raw[0] if raw else "\\0")
        else:
            tokens.append(raw)
    return tokens'''


class PythonCodeGenerator:
    """Translates a C AST into clean, executable Python 3 source code."""

    def __init__(self, expr_types: Optional[dict[int, TypeSpec]] = None) -> None:
        self.expr_types = expr_types or {}
        self.lines: list[str] = []
        self.indent_level = 0
        self.needs_sys = False
        self.needs_math = False
        self.needs_dataclass = False
        self.needs_scanf = False
        self.global_vars: set[str] = set()
        self.var_types: dict[str, TypeSpec] = {}
        self.structs: dict[str, StructDecl] = {}
        self.has_main = False
        self.main_returns_int = False
        self._pre_stmts: list[str] = []
        self._post_stmts: list[str] = []

    def _emit(self, line: str = "") -> None:
        if line:
            self.lines.append("    " * self.indent_level + line)
        else:
            self.lines.append("")

    def generate(self, program: Program) -> str:
        """Generate Python 3 code for the entire Program AST."""
        self.lines = []
        self.indent_level = 0
        self.needs_sys = False
        self.needs_math = False
        self.needs_dataclass = False
        self.needs_scanf = False
        self.global_vars = set()
        self.var_types = {}
        self.structs = {}
        self.has_main = False
        self.main_returns_int = False

        # First pass: collect globals and structs
        for decl in program.declarations:
            if isinstance(decl, (VarDecl, ArrayDecl)):
                self.global_vars.add(decl.name)
            elif isinstance(decl, StructDecl):
                self.structs[decl.name] = decl

        for decl in program.declarations:
            self._gen_top_level(decl)

        header: list[str] = []
        if self.needs_sys:
            header.append("import sys")
        if self.needs_math:
            header.append("import math")
        if self.needs_dataclass:
            header.append("from dataclasses import dataclass, field")
        if header:
            header.append("")

        if self.needs_scanf:
            header.append(SCANF_HELPER)
            header.append("")

        footer: list[str] = []
        if self.has_main:
            footer.append("")
            footer.append('if __name__ == "__main__":')
            if self.main_returns_int:
                self.needs_sys = True
                if "import sys" not in header:
                    header.insert(0, "import sys")
                    if len(header) == 1 or header[1] != "":
                        header.insert(1, "")
                footer.append("    sys.exit(main())")
            else:
                footer.append("    main()")

        all_lines = header + self.lines + footer
        return "\n".join(all_lines).rstrip() + "\n"

    def _default_for_type(self, ts: TypeSpec) -> str:
        if ts.is_struct or ts.base in self.structs:
            return f"{ts.base}()"
        if ts.pointer_depth > 0:
            return '""' if ts.base == "char" else "None"
        return TYPE_DEFAULTS.get(ts.base, "0")

    def _py_type_hint(self, ts: TypeSpec) -> str:
        if ts.is_struct or ts.base in self.structs:
            return ts.base
        if ts.pointer_depth > 0:
            return "str" if ts.base == "char" else "object"
        return PY_TYPE_HINTS.get(ts.base, "int")

    def _gen_top_level(self, node: Node) -> None:
        if isinstance(node, TypedefDecl):
            return
        if isinstance(node, StructDecl):
            self.needs_dataclass = True
            self._emit("@dataclass")
            self._emit(f"class {node.name}:")
            self.indent_level += 1
            if not node.fields:
                self._emit("pass")
            else:
                for f in node.fields:
                    if f.dimensions:
                        init_val = self._build_array_default(f.field_type, f.dimensions)
                        self._emit(f"{f.name}: list = field(default_factory=lambda: {init_val})")
                    elif f.field_type.is_struct or f.field_type.base in self.structs:
                        self._emit(
                            f"{f.name}: {f.field_type.base} = field(default_factory={f.field_type.base})"
                        )
                    else:
                        hint = self._py_type_hint(f.field_type)
                        default = self._default_for_type(f.field_type)
                        self._emit(f"{f.name}: {hint} = {default}")
            self.indent_level -= 1
            self._emit()
            return

        if isinstance(node, FuncDecl):
            if node.body is None:
                return  # Skip forward prototypes
            if node.name == "main":
                self.has_main = True
                self.main_returns_int = node.return_type.base != "void"
            params_str = ", ".join(p.name for p in node.params)
            for p in node.params:
                self.var_types[p.name] = p.param_type
            self._emit(f"def {node.name}({params_str}):")
            self.indent_level += 1
            assigned_globals = self._find_assigned_globals(node.body)
            if assigned_globals:
                self._emit(f"global {', '.join(sorted(assigned_globals))}")
            if not node.body.statements:
                self._emit("pass")
            else:
                for stmt in node.body.statements:
                    self._gen_stmt(stmt)
            self.indent_level -= 1
            self._emit()
            return

        if isinstance(node, (VarDecl, ArrayDecl)):
            self._gen_stmt(node)

    def _find_assigned_globals(self, node: Node) -> set[str]:
        found: set[str] = set()
        if not self.global_vars:
            return found

        def walk(n: object) -> None:
            if isinstance(n, AssignOp) and isinstance(n.target, Identifier):
                if n.target.name in self.global_vars:
                    found.add(n.target.name)
            elif isinstance(n, UnaryOp) and n.op in ("++", "--") and isinstance(n.operand, Identifier):
                if n.operand.name in self.global_vars:
                    found.add(n.operand.name)
            if hasattr(n, "__dataclass_fields__"):
                for fname in n.__dataclass_fields__:
                    val = getattr(n, fname)
                    if isinstance(val, list):
                        for item in val:
                            walk(item)
                    elif isinstance(val, Node):
                        walk(val)

        walk(node)
        return found

    def _build_array_default(self, elem_type: TypeSpec, dims: list[Optional[Expr]]) -> str:
        default = self._default_for_type(elem_type)
        # Build from innermost dimension outward
        expr_str = default
        for idx, dim in enumerate(reversed(dims)):
            size_str = self._gen_expr(dim) if dim is not None else "0"
            if idx == 0 and not (elem_type.is_struct or elem_type.base in self.structs):
                expr_str = f"[{expr_str}] * {size_str}"
            else:
                expr_str = f"[{expr_str} for _ in range({size_str})]"
        return expr_str

    def _gen_stmt(self, node: Node) -> None:
        if isinstance(node, VarDecl):
            self.var_types[node.name] = node.var_type
            if node.init is not None:
                val_str = self._gen_expr_with_side_effects(node.init)
                self._emit_pre()
                self._emit(f"{node.name} = {val_str}")
                self._emit_post()
            else:
                self._emit(f"{node.name} = {self._default_for_type(node.var_type)}")
            return

        if isinstance(node, ArrayDecl):
            self.var_types[node.name] = node.elem_type
            if node.init is None:
                self._emit(f"{node.name} = {self._build_array_default(node.elem_type, node.dimensions)}")
            elif isinstance(node.init, Literal) and node.init.kind == "string":
                self._emit(f"{node.name} = {repr(node.init.value)}")
            elif isinstance(node.init, InitList):
                elems = [self._gen_expr(e) for e in node.init.elements]
                if len(node.dimensions) == 1 and node.dimensions[0] is not None:
                    if isinstance(node.dimensions[0], Literal) and isinstance(node.dimensions[0].value, int):
                        target_len = node.dimensions[0].value
                        if len(elems) < target_len:
                            default = self._default_for_type(node.elem_type)
                            elems.extend([default] * (target_len - len(elems)))
                self._emit(f"{node.name} = [{', '.join(elems)}]")
            else:
                self._emit(f"{node.name} = {self._gen_expr(node.init)}")
            return

        if isinstance(node, Block):
            if not node.statements:
                self._emit("pass")
                return
            for s in node.statements:
                self._gen_stmt(s)
            return

        if isinstance(node, ExprStmt):
            if node.expr is None:
                return
            # Standalone ++x / x++ / --x / x--
            if isinstance(node.expr, UnaryOp) and node.expr.op in ("++", "--"):
                target = self._gen_expr(node.expr.operand)
                op = "+=" if node.expr.op == "++" else "-="
                self._emit(f"{target} {op} 1")
                return
            # Standalone Assignment
            if isinstance(node.expr, AssignOp):
                rhs = self._gen_expr_with_side_effects(node.expr.value)
                lhs = self._gen_expr(node.expr.target)
                self._emit_pre()
                self._emit(f"{lhs} {node.expr.op} {rhs}")
                self._emit_post()
                return
            expr_str = self._gen_expr_with_side_effects(node.expr)
            self._emit_pre()
            if expr_str:
                self._emit(expr_str)
            self._emit_post()
            return

        if isinstance(node, IfStmt):
            cond = self._gen_expr_with_side_effects(node.condition)
            self._emit_pre()
            self._emit(f"if {cond}:")
            self._emit_post()
            self._gen_body(node.then_branch)
            cur_else = node.else_branch
            while isinstance(cur_else, IfStmt):
                elif_cond = self._gen_expr(cur_else.condition)
                self._emit(f"elif {elif_cond}:")
                self._gen_body(cur_else.then_branch)
                cur_else = cur_else.else_branch
            if cur_else is not None:
                self._emit("else:")
                self._gen_body(cur_else)
            return

        if isinstance(node, WhileStmt):
            cond = self._gen_expr(node.condition)
            self._emit(f"while {cond}:")
            self._gen_body(node.body)
            return

        if isinstance(node, DoWhileStmt):
            self._emit("while True:")
            self.indent_level += 1
            if isinstance(node.body, Block):
                for s in node.body.statements:
                    self._gen_stmt(s)
            else:
                self._gen_stmt(node.body)
            cond = self._gen_expr(node.condition)
            self._emit(f"if not ({cond}):")
            self.indent_level += 1
            self._emit("break")
            self.indent_level -= 2
            return

        if isinstance(node, ForStmt):
            if node.init is not None:
                self._gen_stmt(node.init)
            cond = self._gen_expr(node.condition) if node.condition is not None else "True"
            self._emit(f"while {cond}:")
            self.indent_level += 1
            has_continue = self._contains_continue(node.body)
            if node.update is not None and has_continue:
                self._emit("try:")
                self.indent_level += 1
                self._gen_body_inline(node.body)
                self.indent_level -= 1
                self._emit("finally:")
                self.indent_level += 1
                self._gen_stmt(ExprStmt(expr=node.update))
                self.indent_level -= 1
            else:
                self._gen_body_inline(node.body)
                if node.update is not None:
                    self._gen_stmt(ExprStmt(expr=node.update))
            self.indent_level -= 1
            return

        if isinstance(node, SwitchStmt):
            self._gen_switch(node)
            return

        if isinstance(node, BreakStmt):
            self._emit("break")
            return

        if isinstance(node, ContinueStmt):
            self._emit("continue")
            return

        if isinstance(node, ReturnStmt):
            if node.value is None:
                self._emit("return")
            else:
                val = self._gen_expr_with_side_effects(node.value)
                self._emit_pre()
                self._emit(f"return {val}")
                self._emit_post()
            return

    def _gen_body(self, stmt: Node) -> None:
        self.indent_level += 1
        self._gen_body_inline(stmt)
        self.indent_level -= 1

    def _gen_body_inline(self, stmt: Node) -> None:
        if isinstance(stmt, Block):
            if not stmt.statements:
                self._emit("pass")
            else:
                for s in stmt.statements:
                    self._gen_stmt(s)
        else:
            self._gen_stmt(stmt)

    def _contains_continue(self, node: Node) -> bool:
        """Check if a loop body contains a `continue` belonging to this loop (not nested loops)."""
        if isinstance(node, ContinueStmt):
            return True
        if isinstance(node, (ForStmt, WhileStmt, DoWhileStmt)):
            return False
        if isinstance(node, Block):
            return any(self._contains_continue(s) for s in node.statements)
        if isinstance(node, IfStmt):
            if self._contains_continue(node.then_branch):
                return True
            if node.else_branch is not None and self._contains_continue(node.else_branch):
                return True
        return False

    def _gen_switch(self, node: SwitchStmt) -> None:
        """Translate switch/case into if/elif/else (grouping fallthrough empty cases)."""
        expr_str = self._gen_expr(node.expr)
        if not node.cases:
            return

        # Group consecutive empty case labels (e.g. `case 1: case 2: ... break;`)
        groups: list[tuple[list[Optional[Expr]], list[Node]]] = []
        pending_vals: list[Optional[Expr]] = []
        for clause in node.cases:
            pending_vals.append(clause.value)
            if clause.statements:
                groups.append((pending_vals, clause.statements))
                pending_vals = []
        if pending_vals:
            groups.append((pending_vals, []))

        first = True
        for vals, stmts in groups:
            # Strip trailing `break;`
            body_stmts = list(stmts)
            if body_stmts and isinstance(body_stmts[-1], BreakStmt):
                body_stmts.pop()

            is_default = any(v is None for v in vals)
            if is_default:
                self._emit("else:" if not first else "if True:")
            else:
                cond_parts = [f"{expr_str} == {self._gen_expr(v)}" for v in vals if v is not None]
                cond = " or ".join(cond_parts)
                kw = "if" if first else "elif"
                self._emit(f"{kw} {cond}:")
            first = False
            self.indent_level += 1
            if not body_stmts:
                self._emit("pass")
            else:
                for s in body_stmts:
                    self._gen_stmt(s)
            self.indent_level -= 1

    # --- Expressions ---

    def _emit_pre(self) -> None:
        for s in self._pre_stmts:
            self._emit(s)
        self._pre_stmts.clear()

    def _emit_post(self) -> None:
        for s in self._post_stmts:
            self._emit(s)
        self._post_stmts.clear()

    def _gen_expr_with_side_effects(self, expr: Expr) -> str:
        self._pre_stmts.clear()
        self._post_stmts.clear()
        return self._gen_expr(expr)

    def _is_int_expr(self, expr: Expr) -> bool:
        if id(expr) in self.expr_types:
            ts = self.expr_types[id(expr)]
            return ts.base in ("int", "long", "short", "char", "bool") and ts.pointer_depth == 0
        if isinstance(expr, Literal):
            return expr.kind in ("int", "char", "bool")
        if isinstance(expr, Identifier) and expr.name in self.var_types:
            ts = self.var_types[expr.name]
            return ts.base in ("int", "long", "short", "char", "bool") and ts.pointer_depth == 0
        if isinstance(expr, BinaryOp):
            if expr.op in ("+", "-", "*", "/", "%", "<<", ">>", "&", "|", "^"):
                return self._is_int_expr(expr.left) and self._is_int_expr(expr.right)
        return False

    def _gen_expr(self, expr: Expr, parent_prec: int = 0) -> str:
        if isinstance(expr, Literal):
            if expr.kind == "bool":
                return "True" if expr.value else "False"
            if expr.kind == "null":
                return "None"
            return repr(expr.value)

        if isinstance(expr, Identifier):
            return expr.name

        if isinstance(expr, InitList):
            return f"[{', '.join(self._gen_expr(e) for e in expr.elements)}]"

        if isinstance(expr, BinaryOp):
            op = expr.op
            if op == "&&":
                op = "and"
            elif op == "||":
                op = "or"
            elif op == "/" and self._is_int_expr(expr.left) and self._is_int_expr(expr.right):
                left = self._gen_expr(expr.left, OP_PRECEDENCE["/"])
                right = self._gen_expr(expr.right, OP_PRECEDENCE["/"] + 1)
                return f"int({left} / {right})"

            prec = OP_PRECEDENCE.get(op, 0)
            left = self._gen_expr(expr.left, prec)
            right = self._gen_expr(expr.right, prec + 1)
            res = f"{left} {op} {right}"
            if prec < parent_prec:
                return f"({res})"
            return res

        if isinstance(expr, UnaryOp):
            if expr.op in ("++", "--"):
                target = self._gen_expr(expr.operand)
                step = "+=" if expr.op == "++" else "-="
                if expr.is_postfix:
                    self._post_stmts.append(f"{target} {step} 1")
                else:
                    self._pre_stmts.append(f"{target} {step} 1")
                return target
            operand = self._gen_expr(expr.operand, 11)
            if expr.op == "!":
                return f"not {operand}"
            if expr.op in ("*", "&"):
                return operand
            return f"{expr.op}{operand}"

        if isinstance(expr, AssignOp):
            lhs = self._gen_expr(expr.target)
            rhs = self._gen_expr(expr.value)
            return f"{lhs} {expr.op} {rhs}"

        if isinstance(expr, TernaryOp):
            cond = self._gen_expr(expr.condition)
            t = self._gen_expr(expr.true_expr)
            f = self._gen_expr(expr.false_expr)
            res = f"{t} if {cond} else {f}"
            return f"({res})" if parent_prec > 0 else res

        if isinstance(expr, IndexExpr):
            arr = self._gen_expr(expr.array, 12)
            idx = self._gen_expr(expr.index)
            return f"{arr}[{idx}]"

        if isinstance(expr, MemberExpr):
            obj = self._gen_expr(expr.obj, 12)
            return f"{obj}.{expr.member}"

        if isinstance(expr, CastExpr):
            inner = self._gen_expr(expr.expr)
            base = expr.target_type.base
            if base in ("int", "long", "short"):
                return f"int({inner})"
            if base in ("float", "double"):
                return f"float({inner})"
            if base == "bool":
                return f"bool({inner})"
            if base == "char" and expr.target_type.pointer_depth > 0:
                return f"str({inner})"
            return inner

        if isinstance(expr, SizeofExpr):
            if isinstance(expr.target, TypeSpec):
                sizes = {"char": 1, "bool": 1, "short": 2, "int": 4, "float": 4, "long": 8, "double": 8}
                return str(sizes.get(expr.target.base, 8))
            return f"len({self._gen_expr(expr.target)})"

        if isinstance(expr, CallExpr):
            return self._gen_call(expr)

        return ""

    def _gen_call(self, expr: CallExpr) -> str:
        if isinstance(expr.callee, Identifier):
            name = expr.callee.name
            if name == "printf":
                return self._gen_printf(expr.args)
            if name == "scanf":
                return self._gen_scanf(expr.args)
            if name == "puts" and len(expr.args) == 1:
                return f"print({self._gen_expr(expr.args[0])})"
            if name == "putchar" and len(expr.args) == 1:
                arg = self._gen_expr(expr.args[0])
                return f'print(chr({arg}) if isinstance({arg}, int) else {arg}, end="")'
            if name == "strlen" and len(expr.args) == 1:
                return f"len({self._gen_expr(expr.args[0])})"
            if name == "strcmp" and len(expr.args) == 2:
                a = self._gen_expr(expr.args[0])
                b = self._gen_expr(expr.args[1])
                return f"(0 if {a} == {b} else (-1 if {a} < {b} else 1))"
            if name == "fabs" and len(expr.args) == 1:
                return f"abs({self._gen_expr(expr.args[0])})"
            if name in MATH_FUNCS:
                self.needs_math = True
                args_str = ", ".join(self._gen_expr(a) for a in expr.args)
                return f"math.{name}({args_str})"
            if name == "exit":
                self.needs_sys = True
                args_str = ", ".join(self._gen_expr(a) for a in expr.args)
                return f"sys.exit({args_str})"
            if name == "atoi" and len(expr.args) == 1:
                return f"int({self._gen_expr(expr.args[0])})"
            if name == "atof" and len(expr.args) == 1:
                return f"float({self._gen_expr(expr.args[0])})"

        callee_str = self._gen_expr(expr.callee, 12)
        args_str = ", ".join(self._gen_expr(a) for a in expr.args)
        return f"{callee_str}({args_str})"

    def _gen_printf(self, args: list[Expr]) -> str:
        if not args:
            return 'print("", end="")'
        fmt_expr = args[0]
        rest = args[1:]
        if isinstance(fmt_expr, Literal) and fmt_expr.kind == "string":
            fmt = str(fmt_expr.value)
            ends_newline = fmt.endswith("\n")
            if ends_newline:
                fmt = fmt[:-1]
            # Normalize C format specifiers for Python % formatting
            py_fmt = re.sub(r"%l([df])", r"%\1", fmt)
            py_fmt = re.sub(r"%ll([du])", r"%d", py_fmt)
            py_fmt = py_fmt.replace("%u", "%d").replace("%i", "%d")
            end_kw = "" if ends_newline else ', end=""'
            if not rest:
                return f"print({repr(py_fmt)}{end_kw})"
            args_code = [self._gen_expr(a) for a in rest]
            if len(args_code) == 1:
                return f"print({repr(py_fmt)} % ({args_code[0]},){end_kw})"
            return f"print({repr(py_fmt)} % ({', '.join(args_code)}){end_kw})"

        all_args = ", ".join(self._gen_expr(a) for a in args)
        return f'print({all_args}, end="")'

    def _gen_scanf(self, args: list[Expr]) -> str:
        self.needs_scanf = True
        if len(args) < 2:
            return "None"
        fmt_str = self._gen_expr(args[0])
        targets: list[str] = []
        for a in args[1:]:
            if isinstance(a, UnaryOp) and a.op == "&":
                targets.append(self._gen_expr(a.operand))
            else:
                targets.append(self._gen_expr(a))
        if len(targets) == 1:
            return f"{targets[0]} = _c_scanf({fmt_str})[0]"
        return f"{', '.join(targets)} = _c_scanf({fmt_str})"
