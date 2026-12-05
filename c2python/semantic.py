"""Semantic analyzer and scoped symbol table for C AST."""

from __future__ import annotations

from dataclasses import dataclass, field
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
from .errors import SemanticError

BUILTIN_FUNCTIONS: dict[str, str] = {
    "printf": "int",
    "scanf": "int",
    "puts": "int",
    "putchar": "int",
    "getchar": "int",
    "strlen": "int",
    "strcmp": "int",
    "strcpy": "char*",
    "strcat": "char*",
    "abs": "int",
    "fabs": "double",
    "sqrt": "double",
    "pow": "double",
    "sin": "double",
    "cos": "double",
    "tan": "double",
    "floor": "double",
    "ceil": "double",
    "round": "double",
    "fmax": "double",
    "fmin": "double",
    "rand": "int",
    "srand": "void",
    "exit": "void",
    "atoi": "int",
    "atof": "double",
    "malloc": "void*",
    "calloc": "void*",
    "free": "void",
}


@dataclass
class Symbol:
    """Represents a declared variable, function, or type in a scope."""

    name: str
    kind: str  # "var", "array", "func", "struct", "typedef"
    type_spec: Optional[TypeSpec] = None
    params_count: Optional[int] = None


class Scope:
    """Lexical scope holding symbol bindings."""

    def __init__(self, parent: Optional[Scope] = None) -> None:
        self.parent = parent
        self.symbols: dict[str, Symbol] = {}

    def define(self, sym: Symbol, line: int, col: int, allow_redeclare: bool = False) -> None:
        if sym.name in self.symbols and not allow_redeclare:
            raise SemanticError(f"Redeclaration of '{sym.name}' in the same scope", line, col)
        self.symbols[sym.name] = sym

    def lookup(self, name: str) -> Optional[Symbol]:
        cur: Optional[Scope] = self
        while cur is not None:
            if name in cur.symbols:
                return cur.symbols[name]
            cur = cur.parent
        return None


class SemanticAnalyzer:
    """Performs scope resolution, control-flow validation, and basic type checking."""

    def __init__(self) -> None:
        self.global_scope = Scope()
        for fname, ret in BUILTIN_FUNCTIONS.items():
            self.global_scope.symbols[fname] = Symbol(
                name=fname,
                kind="func",
                type_spec=TypeSpec(base=ret.rstrip("*"), pointer_depth=ret.count("*")),
            )
        self.scope = self.global_scope
        self.loop_depth = 0
        self.switch_depth = 0
        self.in_function = False
        self.structs: dict[str, StructDecl] = {}
        self.typedefs: dict[str, TypeSpec] = {}
        self.expr_types: dict[int, TypeSpec] = {}

    def _enter_scope(self) -> None:
        self.scope = Scope(parent=self.scope)

    def _exit_scope(self) -> None:
        if self.scope.parent is not None:
            self.scope = self.scope.parent

    def analyze(self, program: Program) -> dict[int, TypeSpec]:
        """Analyze the Program AST and return inferred expression types keyed by id(expr)."""
        for decl in program.declarations:
            self._visit_node(decl)
        return self.expr_types

    def _resolve_type(self, ts: TypeSpec) -> TypeSpec:
        if ts.base in self.typedefs and not ts.is_struct:
            target = self.typedefs[ts.base]
            return TypeSpec(
                base=target.base,
                pointer_depth=target.pointer_depth + ts.pointer_depth,
                is_unsigned=target.is_unsigned or ts.is_unsigned,
                is_const=target.is_const or ts.is_const,
                is_struct=target.is_struct,
            )
        return ts

    def _visit_node(self, node: Node) -> None:
        if isinstance(node, StructDecl):
            self.structs[node.name] = node
            self.scope.define(
                Symbol(name=node.name, kind="struct", type_spec=TypeSpec(base=node.name, is_struct=True)),
                node.line,
                node.col,
                allow_redeclare=True,
            )
        elif isinstance(node, TypedefDecl):
            self.typedefs[node.alias] = node.target_type
            self.scope.define(
                Symbol(name=node.alias, kind="typedef", type_spec=node.target_type),
                node.line,
                node.col,
                allow_redeclare=True,
            )
        elif isinstance(node, FuncDecl):
            self.scope.define(
                Symbol(
                    name=node.name,
                    kind="func",
                    type_spec=self._resolve_type(node.return_type),
                    params_count=len(node.params),
                ),
                node.line,
                node.col,
                allow_redeclare=True,
            )
            if node.body is not None:
                prev_in_func = self.in_function
                self.in_function = True
                self._enter_scope()
                for param in node.params:
                    self.scope.define(
                        Symbol(
                            name=param.name,
                            kind="array" if param.is_array else "var",
                            type_spec=self._resolve_type(param.param_type),
                        ),
                        param.line,
                        param.col,
                    )
                for stmt in node.body.statements:
                    self._visit_node(stmt)
                self._exit_scope()
                self.in_function = prev_in_func
        elif isinstance(node, VarDecl):
            resolved = self._resolve_type(node.var_type)
            if node.init is not None:
                self._infer_expr(node.init)
            self.scope.define(
                Symbol(name=node.name, kind="var", type_spec=resolved),
                node.line,
                node.col,
            )
        elif isinstance(node, ArrayDecl):
            resolved = self._resolve_type(node.elem_type)
            for dim in node.dimensions:
                if dim is not None:
                    self._infer_expr(dim)
            if node.init is not None:
                self._infer_expr(node.init)
            self.scope.define(
                Symbol(name=node.name, kind="array", type_spec=resolved),
                node.line,
                node.col,
            )
        elif isinstance(node, Block):
            self._enter_scope()
            for stmt in node.statements:
                self._visit_node(stmt)
            self._exit_scope()
        elif isinstance(node, ExprStmt):
            if node.expr is not None:
                self._infer_expr(node.expr)
        elif isinstance(node, IfStmt):
            self._infer_expr(node.condition)
            self._visit_node(node.then_branch)
            if node.else_branch is not None:
                self._visit_node(node.else_branch)
        elif isinstance(node, WhileStmt):
            self._infer_expr(node.condition)
            self.loop_depth += 1
            self._visit_node(node.body)
            self.loop_depth -= 1
        elif isinstance(node, DoWhileStmt):
            self.loop_depth += 1
            self._visit_node(node.body)
            self.loop_depth -= 1
            self._infer_expr(node.condition)
        elif isinstance(node, ForStmt):
            self._enter_scope()
            if node.init is not None:
                self._visit_node(node.init)
            if node.condition is not None:
                self._infer_expr(node.condition)
            if node.update is not None:
                self._infer_expr(node.update)
            self.loop_depth += 1
            self._visit_node(node.body)
            self.loop_depth -= 1
            self._exit_scope()
        elif isinstance(node, SwitchStmt):
            self._infer_expr(node.expr)
            self.switch_depth += 1
            for clause in node.cases:
                if clause.value is not None:
                    self._infer_expr(clause.value)
                for stmt in clause.statements:
                    self._visit_node(stmt)
            self.switch_depth -= 1
        elif isinstance(node, BreakStmt):
            if self.loop_depth == 0 and self.switch_depth == 0:
                raise SemanticError("'break' statement not within loop or switch", node.line, node.col)
        elif isinstance(node, ContinueStmt):
            if self.loop_depth == 0:
                raise SemanticError("'continue' statement not within a loop", node.line, node.col)
        elif isinstance(node, ReturnStmt):
            if not self.in_function:
                raise SemanticError("'return' statement outside of function", node.line, node.col)
            if node.value is not None:
                self._infer_expr(node.value)

    def _infer_expr(self, expr: Expr) -> TypeSpec:
        ts = self._compute_expr_type(expr)
        self.expr_types[id(expr)] = ts
        return ts

    def _compute_expr_type(self, expr: Expr) -> TypeSpec:
        if isinstance(expr, Literal):
            if expr.kind == "int":
                return TypeSpec(base="int")
            if expr.kind == "float":
                return TypeSpec(base="double")
            if expr.kind == "char":
                return TypeSpec(base="char")
            if expr.kind == "string":
                return TypeSpec(base="char", pointer_depth=1)
            if expr.kind == "bool":
                return TypeSpec(base="bool")
            return TypeSpec(base="void", pointer_depth=1)

        if isinstance(expr, Identifier):
            sym = self.scope.lookup(expr.name)
            if sym is None:
                raise SemanticError(f"Undeclared identifier '{expr.name}'", expr.line, expr.col)
            return sym.type_spec or TypeSpec(base="int")

        if isinstance(expr, InitList):
            for el in expr.elements:
                self._infer_expr(el)
            return TypeSpec(base="int")

        if isinstance(expr, BinaryOp):
            lt = self._infer_expr(expr.left)
            rt = self._infer_expr(expr.right)
            if expr.op in ("==", "!=", "<", ">", "<=", ">=", "&&", "||"):
                return TypeSpec(base="bool")
            if lt.base in ("double", "float") or rt.base in ("double", "float"):
                return TypeSpec(base="double")
            return TypeSpec(base="int")

        if isinstance(expr, UnaryOp):
            ot = self._infer_expr(expr.operand)
            if expr.op == "!":
                return TypeSpec(base="bool")
            if expr.op == "&":
                return TypeSpec(base=ot.base, pointer_depth=ot.pointer_depth + 1, is_struct=ot.is_struct)
            if expr.op == "*" and ot.pointer_depth > 0:
                return TypeSpec(base=ot.base, pointer_depth=ot.pointer_depth - 1, is_struct=ot.is_struct)
            return ot

        if isinstance(expr, AssignOp):
            lt = self._infer_expr(expr.target)
            self._infer_expr(expr.value)
            return lt

        if isinstance(expr, TernaryOp):
            self._infer_expr(expr.condition)
            tt = self._infer_expr(expr.true_expr)
            ft = self._infer_expr(expr.false_expr)
            if tt.base in ("double", "float") or ft.base in ("double", "float"):
                return TypeSpec(base="double")
            return tt

        if isinstance(expr, CallExpr):
            ct = self._infer_expr(expr.callee)
            for arg in expr.args:
                self._infer_expr(arg)
            return ct

        if isinstance(expr, IndexExpr):
            at = self._infer_expr(expr.array)
            self._infer_expr(expr.index)
            return at

        if isinstance(expr, MemberExpr):
            ot = self._infer_expr(expr.obj)
            sdecl = self.structs.get(ot.base)
            if sdecl is not None:
                for f in sdecl.fields:
                    if f.name == expr.member:
                        return self._resolve_type(f.field_type)
            return TypeSpec(base="int")

        if isinstance(expr, CastExpr):
            self._infer_expr(expr.expr)
            return self._resolve_type(expr.target_type)

        if isinstance(expr, SizeofExpr):
            if isinstance(expr.target, Expr):
                self._infer_expr(expr.target)
            return TypeSpec(base="int")

        return TypeSpec(base="int")
