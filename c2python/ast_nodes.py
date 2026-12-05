"""Abstract Syntax Tree (AST) node definitions for C."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TypeSpec:
    """Represents a C type specification."""

    base: str
    pointer_depth: int = 0
    is_unsigned: bool = False
    is_const: bool = False
    is_struct: bool = False

    def __str__(self) -> str:
        parts: list[str] = []
        if self.is_const:
            parts.append("const")
        if self.is_unsigned:
            parts.append("unsigned")
        if self.is_struct:
            parts.append("struct")
        parts.append(self.base)
        return " ".join(parts) + ("*" * self.pointer_depth)


@dataclass
class Node:
    """Base AST node."""

    line: int = field(default=0, kw_only=True)
    col: int = field(default=0, kw_only=True)


@dataclass
class Program(Node):
    """Root AST node containing top-level declarations."""

    declarations: list[Node] = field(default_factory=list)


@dataclass
class Param(Node):
    """Function parameter."""

    param_type: TypeSpec
    name: str
    is_array: bool = False


@dataclass
class VarDecl(Node):
    """Variable declaration (optionally with initializer)."""

    var_type: TypeSpec
    name: str
    init: Optional[Expr] = None


@dataclass
class ArrayDecl(Node):
    """Array declaration (1D or multi-dimensional)."""

    elem_type: TypeSpec
    name: str
    dimensions: list[Optional[Expr]] = field(default_factory=list)
    init: Optional[InitList | Expr] = None


@dataclass
class StructField(Node):
    """Field inside a struct definition."""

    field_type: TypeSpec
    name: str
    dimensions: list[Optional[Expr]] = field(default_factory=list)


@dataclass
class StructDecl(Node):
    """Struct type definition."""

    name: str
    fields: list[StructField] = field(default_factory=list)


@dataclass
class TypedefDecl(Node):
    """Typedef alias declaration."""

    target_type: TypeSpec
    alias: str


@dataclass
class FuncDecl(Node):
    """Function definition or prototype."""

    return_type: TypeSpec
    name: str
    params: list[Param] = field(default_factory=list)
    body: Optional[Block] = None


# --- Statements ---


@dataclass
class Stmt(Node):
    """Base statement node."""


@dataclass
class Block(Stmt):
    """Compound statement `{ ... }`."""

    statements: list[Node] = field(default_factory=list)


@dataclass
class ExprStmt(Stmt):
    """Expression statement `expr;` or empty `;`."""

    expr: Optional[Expr] = None


@dataclass
class IfStmt(Stmt):
    """If / else-if / else statement."""

    condition: Expr
    then_branch: Stmt
    else_branch: Optional[Stmt] = None


@dataclass
class WhileStmt(Stmt):
    """While loop."""

    condition: Expr
    body: Stmt


@dataclass
class DoWhileStmt(Stmt):
    """Do-while loop."""

    body: Stmt
    condition: Expr


@dataclass
class ForStmt(Stmt):
    """For loop."""

    init: Optional[Node] = None
    condition: Optional[Expr] = None
    update: Optional[Expr] = None
    body: Stmt = field(default_factory=Block)


@dataclass
class CaseClause(Node):
    """A single case or default clause in a switch statement."""

    value: Optional[Expr]  # None represents 'default'
    statements: list[Node] = field(default_factory=list)


@dataclass
class SwitchStmt(Stmt):
    """Switch statement."""

    expr: Expr
    cases: list[CaseClause] = field(default_factory=list)


@dataclass
class BreakStmt(Stmt):
    """Break statement."""


@dataclass
class ContinueStmt(Stmt):
    """Continue statement."""


@dataclass
class ReturnStmt(Stmt):
    """Return statement."""

    value: Optional[Expr] = None


# --- Expressions ---


@dataclass
class Expr(Node):
    """Base expression node."""


@dataclass
class Literal(Expr):
    """Integer, float, char, string, or boolean/NULL literal."""

    value: object
    kind: str  # "int", "float", "char", "string", "bool", "null"


@dataclass
class Identifier(Expr):
    """Variable or function identifier."""

    name: str


@dataclass
class InitList(Expr):
    """Brace-enclosed initializer list `{1, 2, 3}`."""

    elements: list[Expr] = field(default_factory=list)


@dataclass
class BinaryOp(Expr):
    """Binary operation `left op right`."""

    op: str
    left: Expr
    right: Expr


@dataclass
class UnaryOp(Expr):
    """Unary operation (`-x`, `!x`, `++x`, `x++`, `&x`, `*x`, etc.)."""

    op: str
    operand: Expr
    is_postfix: bool = False


@dataclass
class AssignOp(Expr):
    """Assignment or compound assignment (`=`, `+=`, `-=`, etc.)."""

    op: str
    target: Expr
    value: Expr


@dataclass
class TernaryOp(Expr):
    """Conditional expression `cond ? true_expr : false_expr`."""

    condition: Expr
    true_expr: Expr
    false_expr: Expr


@dataclass
class CallExpr(Expr):
    """Function call `callee(args...)`."""

    callee: Expr
    args: list[Expr] = field(default_factory=list)


@dataclass
class IndexExpr(Expr):
    """Array subscript `array[index]`."""

    array: Expr
    index: Expr


@dataclass
class MemberExpr(Expr):
    """Struct member access `obj.member` or `ptr->member`."""

    obj: Expr
    member: str
    is_arrow: bool = False


@dataclass
class CastExpr(Expr):
    """Type cast `(type)expr`."""

    target_type: TypeSpec
    expr: Expr


@dataclass
class SizeofExpr(Expr):
    """`sizeof(type)` or `sizeof(expr)`."""

    target: TypeSpec | Expr
