"""Recursive-descent parser for C source tokens."""

from __future__ import annotations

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
    Param,
    Program,
    ReturnStmt,
    SizeofExpr,
    Stmt,
    StructDecl,
    StructField,
    SwitchStmt,
    TernaryOp,
    TypedefDecl,
    TypeSpec,
    UnaryOp,
    VarDecl,
    WhileStmt,
)
from .errors import ParserError
from .lexer import Token, TokenType

BASE_TYPE_TOKENS = {
    TokenType.VOID,
    TokenType.CHAR,
    TokenType.SHORT,
    TokenType.INT,
    TokenType.LONG,
    TokenType.FLOAT,
    TokenType.DOUBLE,
    TokenType.BOOL,
    TokenType.SIGNED,
    TokenType.UNSIGNED,
}

TYPE_QUALIFIER_TOKENS = {
    TokenType.CONST,
    TokenType.VOLATILE,
    TokenType.STATIC,
    TokenType.EXTERN,
    TokenType.REGISTER,
    TokenType.AUTO,
}

ASSIGN_OPS = {
    TokenType.ASSIGN: "=",
    TokenType.PLUS_ASSIGN: "+=",
    TokenType.MINUS_ASSIGN: "-=",
    TokenType.STAR_ASSIGN: "*=",
    TokenType.SLASH_ASSIGN: "/=",
    TokenType.PERCENT_ASSIGN: "%=",
    TokenType.AMP_ASSIGN: "&=",
    TokenType.PIPE_ASSIGN: "|=",
    TokenType.CARET_ASSIGN: "^=",
    TokenType.LSHIFT_ASSIGN: "<<=",
    TokenType.RSHIFT_ASSIGN: ">>=",
}


class Parser:
    """Parses a stream of Tokens into a C AST."""

    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.pos = 0
        self.typedefs: set[str] = set()

    def _peek(self, offset: int = 0) -> Token:
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def _current(self) -> Token:
        return self._peek(0)

    def _advance(self) -> Token:
        tok = self._current()
        if tok.type != TokenType.EOF:
            self.pos += 1
        return tok

    def _check(self, *types: TokenType) -> bool:
        return self._current().type in types

    def _match(self, *types: TokenType) -> Optional[Token]:
        if self._check(*types):
            return self._advance()
        return None

    def _expect(self, tok_type: TokenType, message: str) -> Token:
        if self._check(tok_type):
            return self._advance()
        tok = self._current()
        raise ParserError(f"{message} (got {tok.type.name} {tok.lexeme!r})", tok.line, tok.col)

    def _is_type_start(self, offset: int = 0) -> bool:
        tok = self._peek(offset)
        if tok.type in BASE_TYPE_TOKENS or tok.type in TYPE_QUALIFIER_TOKENS:
            return True
        if tok.type == TokenType.STRUCT:
            return True
        if tok.type == TokenType.IDENT and tok.lexeme in self.typedefs:
            return True
        return False

    def parse(self) -> Program:
        """Parse the entire translation unit into a Program AST."""
        decls: list[Node] = []
        while not self._check(TokenType.EOF):
            decls.extend(self._parse_top_level())
        return Program(declarations=decls, line=1, col=1)

    def _parse_type_spec(self) -> TypeSpec:
        is_const = False
        is_unsigned = False
        is_struct = False
        parts: list[str] = []

        while self._check(*TYPE_QUALIFIER_TOKENS):
            q = self._advance()
            if q.type == TokenType.CONST:
                is_const = True

        if self._match(TokenType.STRUCT):
            is_struct = True
            name_tok = self._expect(TokenType.IDENT, "Expected struct name")
            base = name_tok.lexeme
        elif self._check(TokenType.IDENT) and self._current().lexeme in self.typedefs:
            base = self._advance().lexeme
        else:
            while self._check(*BASE_TYPE_TOKENS):
                t = self._advance()
                if t.type == TokenType.UNSIGNED:
                    is_unsigned = True
                elif t.type == TokenType.SIGNED:
                    continue
                else:
                    parts.append(t.lexeme)
            if not parts:
                if is_unsigned:
                    parts.append("int")
                else:
                    tok = self._current()
                    raise ParserError("Expected type specifier", tok.line, tok.col)
            # Collapse `long long` / `long int` -> `long`
            if "double" in parts:
                base = "double"
            elif "float" in parts:
                base = "float"
            elif "char" in parts:
                base = "char"
            elif "short" in parts:
                base = "short"
            elif "long" in parts:
                base = "long"
            elif "void" in parts:
                base = "void"
            elif "bool" in parts or "_Bool" in parts:
                base = "bool"
            else:
                base = "int"

        pointer_depth = 0
        while self._match(TokenType.STAR):
            pointer_depth += 1
            while self._check(TokenType.CONST, TokenType.VOLATILE):
                self._advance()

        return TypeSpec(
            base=base,
            pointer_depth=pointer_depth,
            is_unsigned=is_unsigned,
            is_const=is_const,
            is_struct=is_struct,
        )

    def _parse_struct_body(self, name: str, line: int, col: int) -> StructDecl:
        self._expect(TokenType.LBRACE, "Expected '{' for struct body")
        fields: list[StructField] = []
        while not self._check(TokenType.RBRACE, TokenType.EOF):
            ftype = self._parse_type_spec()
            while True:
                p_depth = ftype.pointer_depth
                while self._match(TokenType.STAR):
                    p_depth += 1
                actual_type = TypeSpec(
                    base=ftype.base,
                    pointer_depth=p_depth,
                    is_unsigned=ftype.is_unsigned,
                    is_const=ftype.is_const,
                    is_struct=ftype.is_struct,
                )
                fname = self._expect(TokenType.IDENT, "Expected struct field name")
                dims = self._parse_array_dims()
                fields.append(
                    StructField(
                        field_type=actual_type,
                        name=fname.lexeme,
                        dimensions=dims,
                        line=fname.line,
                        col=fname.col,
                    )
                )
                if not self._match(TokenType.COMMA):
                    break
            self._expect(TokenType.SEMICOLON, "Expected ';' after struct field")
        self._expect(TokenType.RBRACE, "Expected '}' after struct body")
        return StructDecl(name=name, fields=fields, line=line, col=col)

    def _parse_top_level(self) -> list[Node]:
        tok = self._current()
        if self._match(TokenType.TYPEDEF):
            return self._parse_typedef(tok.line, tok.col)

        # Standalone struct definition: `struct Point { ... };`
        if (
            self._check(TokenType.STRUCT)
            and self._peek(1).type == TokenType.IDENT
            and self._peek(2).type == TokenType.LBRACE
        ):
            self._advance()  # struct
            name_tok = self._advance()
            sdecl = self._parse_struct_body(name_tok.lexeme, tok.line, tok.col)
            if self._match(TokenType.SEMICOLON):
                return [sdecl]
            # `struct Point { ... } p1, p2;`
            var_type = TypeSpec(base=name_tok.lexeme, is_struct=True)
            decls: list[Node] = [sdecl]
            decls.extend(self._parse_declarator_list(var_type))
            self._expect(TokenType.SEMICOLON, "Expected ';'")
            return decls

        base_type = self._parse_type_spec()
        name_tok = self._expect(TokenType.IDENT, "Expected declaration identifier")

        # Function declaration / definition
        if self._check(TokenType.LPAREN):
            return [self._parse_func_decl(base_type, name_tok)]

        # Global variable / array declaration(s)
        decls = [self._finish_var_or_array_decl(base_type, name_tok)]
        while self._match(TokenType.COMMA):
            p_depth = base_type.pointer_depth
            while self._match(TokenType.STAR):
                p_depth += 1
            vt = TypeSpec(
                base=base_type.base,
                pointer_depth=p_depth,
                is_unsigned=base_type.is_unsigned,
                is_const=base_type.is_const,
                is_struct=base_type.is_struct,
            )
            nt = self._expect(TokenType.IDENT, "Expected variable name")
            decls.append(self._finish_var_or_array_decl(vt, nt))
        self._expect(TokenType.SEMICOLON, "Expected ';' after global declaration")
        return decls

    def _parse_typedef(self, line: int, col: int) -> list[Node]:
        results: list[Node] = []
        if self._check(TokenType.STRUCT):
            self._advance()
            struct_name = ""
            if self._check(TokenType.IDENT):
                struct_name = self._advance().lexeme
            if self._check(TokenType.LBRACE):
                if not struct_name:
                    # Anonymous struct typedef: peek ahead or use alias
                    sdecl = self._parse_struct_body("__anon_struct", line, col)
                    alias_tok = self._expect(TokenType.IDENT, "Expected typedef alias")
                    sdecl.name = alias_tok.lexeme
                    self.typedefs.add(alias_tok.lexeme)
                    self._expect(TokenType.SEMICOLON, "Expected ';'")
                    results.append(sdecl)
                    return results
                sdecl = self._parse_struct_body(struct_name, line, col)
                results.append(sdecl)
            alias_tok = self._expect(TokenType.IDENT, "Expected typedef alias")
            self.typedefs.add(alias_tok.lexeme)
            self._expect(TokenType.SEMICOLON, "Expected ';'")
            results.append(
                TypedefDecl(
                    target_type=TypeSpec(base=struct_name, is_struct=True),
                    alias=alias_tok.lexeme,
                    line=line,
                    col=col,
                )
            )
            return results

        target = self._parse_type_spec()
        alias_tok = self._expect(TokenType.IDENT, "Expected typedef alias")
        self.typedefs.add(alias_tok.lexeme)
        self._expect(TokenType.SEMICOLON, "Expected ';'")
        results.append(TypedefDecl(target_type=target, alias=alias_tok.lexeme, line=line, col=col))
        return results

    def _parse_declarator_list(self, base_type: TypeSpec) -> list[Node]:
        decls: list[Node] = []
        while True:
            p_depth = base_type.pointer_depth
            while self._match(TokenType.STAR):
                p_depth += 1
            vt = TypeSpec(
                base=base_type.base,
                pointer_depth=p_depth,
                is_unsigned=base_type.is_unsigned,
                is_const=base_type.is_const,
                is_struct=base_type.is_struct,
            )
            nt = self._expect(TokenType.IDENT, "Expected identifier")
            decls.append(self._finish_var_or_array_decl(vt, nt))
            if not self._match(TokenType.COMMA):
                break
        return decls

    def _parse_array_dims(self) -> list[Optional[Expr]]:
        dims: list[Optional[Expr]] = []
        while self._match(TokenType.LBRACKET):
            if self._check(TokenType.RBRACKET):
                dims.append(None)
            else:
                dims.append(self._parse_expr())
            self._expect(TokenType.RBRACKET, "Expected ']' after array dimension")
        return dims

    def _finish_var_or_array_decl(self, var_type: TypeSpec, name_tok: Token) -> Node:
        dims = self._parse_array_dims()
        if dims:
            init = None
            if self._match(TokenType.ASSIGN):
                init = self._parse_initializer()
            return ArrayDecl(
                elem_type=var_type,
                name=name_tok.lexeme,
                dimensions=dims,
                init=init,
                line=name_tok.line,
                col=name_tok.col,
            )
        init_expr = None
        if self._match(TokenType.ASSIGN):
            init_expr = self._parse_expr()
        return VarDecl(
            var_type=var_type,
            name=name_tok.lexeme,
            init=init_expr,
            line=name_tok.line,
            col=name_tok.col,
        )

    def _parse_initializer(self) -> InitList | Expr:
        if self._match(TokenType.LBRACE):
            tok = self._current()
            elements: list[Expr] = []
            while not self._check(TokenType.RBRACE, TokenType.EOF):
                if self._check(TokenType.LBRACE):
                    elements.append(self._parse_initializer())
                else:
                    elements.append(self._parse_assignment())
                if not self._match(TokenType.COMMA):
                    break
            self._expect(TokenType.RBRACE, "Expected '}' at end of initializer list")
            return InitList(elements=elements, line=tok.line, col=tok.col)
        return self._parse_assignment()

    def _parse_func_decl(self, return_type: TypeSpec, name_tok: Token) -> FuncDecl:
        self._expect(TokenType.LPAREN, "Expected '('")
        params: list[Param] = []
        if not self._check(TokenType.RPAREN):
            # Handle `foo(void)`
            if self._check(TokenType.VOID) and self._peek(1).type == TokenType.RPAREN:
                self._advance()
            else:
                while True:
                    ptype = self._parse_type_spec()
                    pname_tok = self._expect(TokenType.IDENT, "Expected parameter name")
                    dims = self._parse_array_dims()
                    params.append(
                        Param(
                            param_type=ptype,
                            name=pname_tok.lexeme,
                            is_array=bool(dims),
                            line=pname_tok.line,
                            col=pname_tok.col,
                        )
                    )
                    if not self._match(TokenType.COMMA):
                        break
        self._expect(TokenType.RPAREN, "Expected ')' after parameters")
        if self._match(TokenType.SEMICOLON):
            return FuncDecl(
                return_type=return_type,
                name=name_tok.lexeme,
                params=params,
                body=None,
                line=name_tok.line,
                col=name_tok.col,
            )
        body = self._parse_block()
        return FuncDecl(
            return_type=return_type,
            name=name_tok.lexeme,
            params=params,
            body=body,
            line=name_tok.line,
            col=name_tok.col,
        )

    def _parse_block(self) -> Block:
        lbrace = self._expect(TokenType.LBRACE, "Expected '{'")
        stmts: list[Node] = []
        while not self._check(TokenType.RBRACE, TokenType.EOF):
            if self._is_type_start():
                stmts.extend(self._parse_local_decl())
            else:
                stmts.append(self._parse_stmt())
        self._expect(TokenType.RBRACE, "Expected '}'")
        return Block(statements=stmts, line=lbrace.line, col=lbrace.col)

    def _parse_local_decl(self) -> list[Node]:
        base_type = self._parse_type_spec()
        decls = self._parse_declarator_list(base_type)
        self._expect(TokenType.SEMICOLON, "Expected ';' after variable declaration")
        return decls

    def _parse_stmt(self) -> Stmt:
        tok = self._current()
        if self._check(TokenType.LBRACE):
            return self._parse_block()
        if self._match(TokenType.IF):
            return self._parse_if(tok.line, tok.col)
        if self._match(TokenType.WHILE):
            return self._parse_while(tok.line, tok.col)
        if self._match(TokenType.DO):
            return self._parse_do_while(tok.line, tok.col)
        if self._match(TokenType.FOR):
            return self._parse_for(tok.line, tok.col)
        if self._match(TokenType.SWITCH):
            return self._parse_switch(tok.line, tok.col)
        if self._match(TokenType.BREAK):
            self._expect(TokenType.SEMICOLON, "Expected ';' after break")
            return BreakStmt(line=tok.line, col=tok.col)
        if self._match(TokenType.CONTINUE):
            self._expect(TokenType.SEMICOLON, "Expected ';' after continue")
            return ContinueStmt(line=tok.line, col=tok.col)
        if self._match(TokenType.RETURN):
            val = None if self._check(TokenType.SEMICOLON) else self._parse_expr()
            self._expect(TokenType.SEMICOLON, "Expected ';' after return")
            return ReturnStmt(value=val, line=tok.line, col=tok.col)
        if self._match(TokenType.SEMICOLON):
            return ExprStmt(expr=None, line=tok.line, col=tok.col)
        expr = self._parse_expr()
        self._expect(TokenType.SEMICOLON, "Expected ';' after expression")
        return ExprStmt(expr=expr, line=tok.line, col=tok.col)

    def _parse_if(self, line: int, col: int) -> IfStmt:
        self._expect(TokenType.LPAREN, "Expected '(' after 'if'")
        cond = self._parse_expr()
        self._expect(TokenType.RPAREN, "Expected ')' after if condition")
        then_branch = self._parse_stmt()
        else_branch = self._parse_stmt() if self._match(TokenType.ELSE) else None
        return IfStmt(condition=cond, then_branch=then_branch, else_branch=else_branch, line=line, col=col)

    def _parse_while(self, line: int, col: int) -> WhileStmt:
        self._expect(TokenType.LPAREN, "Expected '(' after 'while'")
        cond = self._parse_expr()
        self._expect(TokenType.RPAREN, "Expected ')' after while condition")
        body = self._parse_stmt()
        return WhileStmt(condition=cond, body=body, line=line, col=col)

    def _parse_do_while(self, line: int, col: int) -> DoWhileStmt:
        body = self._parse_stmt()
        self._expect(TokenType.WHILE, "Expected 'while' after do body")
        self._expect(TokenType.LPAREN, "Expected '(' after 'while'")
        cond = self._parse_expr()
        self._expect(TokenType.RPAREN, "Expected ')' after do-while condition")
        self._expect(TokenType.SEMICOLON, "Expected ';' after do-while")
        return DoWhileStmt(body=body, condition=cond, line=line, col=col)

    def _parse_for(self, line: int, col: int) -> ForStmt:
        self._expect(TokenType.LPAREN, "Expected '(' after 'for'")
        init: Optional[Node] = None
        if not self._match(TokenType.SEMICOLON):
            if self._is_type_start():
                decls = self._parse_local_decl()
                init = decls[0] if len(decls) == 1 else Block(statements=decls, line=line, col=col)
            else:
                expr = self._parse_expr()
                self._expect(TokenType.SEMICOLON, "Expected ';' after for-init")
                init = ExprStmt(expr=expr, line=expr.line, col=expr.col)

        cond: Optional[Expr] = None
        if not self._check(TokenType.SEMICOLON):
            cond = self._parse_expr()
        self._expect(TokenType.SEMICOLON, "Expected ';' after for-condition")

        update: Optional[Expr] = None
        if not self._check(TokenType.RPAREN):
            update = self._parse_expr()
        self._expect(TokenType.RPAREN, "Expected ')' after for-update")

        body = self._parse_stmt()
        return ForStmt(init=init, condition=cond, update=update, body=body, line=line, col=col)

    def _parse_switch(self, line: int, col: int) -> SwitchStmt:
        self._expect(TokenType.LPAREN, "Expected '(' after 'switch'")
        expr = self._parse_expr()
        self._expect(TokenType.RPAREN, "Expected ')' after switch expression")
        self._expect(TokenType.LBRACE, "Expected '{' for switch body")

        cases: list[CaseClause] = []
        while not self._check(TokenType.RBRACE, TokenType.EOF):
            ctok = self._current()
            if self._match(TokenType.CASE):
                val = self._parse_expr()
                self._expect(TokenType.COLON, "Expected ':' after case value")
            elif self._match(TokenType.DEFAULT):
                val = None
                self._expect(TokenType.COLON, "Expected ':' after default")
            else:
                raise ParserError("Expected 'case' or 'default' inside switch", ctok.line, ctok.col)

            stmts: list[Node] = []
            while not self._check(TokenType.CASE, TokenType.DEFAULT, TokenType.RBRACE, TokenType.EOF):
                if self._is_type_start():
                    stmts.extend(self._parse_local_decl())
                else:
                    stmts.append(self._parse_stmt())
            cases.append(CaseClause(value=val, statements=stmts, line=ctok.line, col=ctok.col))

        self._expect(TokenType.RBRACE, "Expected '}' after switch body")
        return SwitchStmt(expr=expr, cases=cases, line=line, col=col)

    # --- Expressions ---

    def _parse_expr(self) -> Expr:
        return self._parse_assignment()

    def _parse_assignment(self) -> Expr:
        left = self._parse_ternary()
        if self._current().type in ASSIGN_OPS:
            op_tok = self._advance()
            right = self._parse_assignment()
            return AssignOp(
                op=ASSIGN_OPS[op_tok.type],
                target=left,
                value=right,
                line=op_tok.line,
                col=op_tok.col,
            )
        return left

    def _parse_ternary(self) -> Expr:
        cond = self._parse_logical_or()
        if self._match(TokenType.QUESTION):
            q_line, q_col = cond.line, cond.col
            true_expr = self._parse_expr()
            self._expect(TokenType.COLON, "Expected ':' in ternary expression")
            false_expr = self._parse_ternary()
            return TernaryOp(condition=cond, true_expr=true_expr, false_expr=false_expr, line=q_line, col=q_col)
        return cond

    def _parse_logical_or(self) -> Expr:
        left = self._parse_logical_and()
        while tok := self._match(TokenType.OR):
            right = self._parse_logical_and()
            left = BinaryOp(op="||", left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_logical_and(self) -> Expr:
        left = self._parse_bit_or()
        while tok := self._match(TokenType.AND):
            right = self._parse_bit_or()
            left = BinaryOp(op="&&", left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_bit_or(self) -> Expr:
        left = self._parse_bit_xor()
        while tok := self._match(TokenType.PIPE):
            right = self._parse_bit_xor()
            left = BinaryOp(op="|", left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_bit_xor(self) -> Expr:
        left = self._parse_bit_and()
        while tok := self._match(TokenType.CARET):
            right = self._parse_bit_and()
            left = BinaryOp(op="^", left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_bit_and(self) -> Expr:
        left = self._parse_equality()
        while tok := self._match(TokenType.AMP):
            right = self._parse_equality()
            left = BinaryOp(op="&", left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_equality(self) -> Expr:
        left = self._parse_relational()
        while tok := self._match(TokenType.EQ, TokenType.NEQ):
            right = self._parse_relational()
            left = BinaryOp(op=tok.lexeme, left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_relational(self) -> Expr:
        left = self._parse_shift()
        while tok := self._match(TokenType.LT, TokenType.GT, TokenType.LE, TokenType.GE):
            right = self._parse_shift()
            left = BinaryOp(op=tok.lexeme, left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_shift(self) -> Expr:
        left = self._parse_additive()
        while tok := self._match(TokenType.LSHIFT, TokenType.RSHIFT):
            right = self._parse_additive()
            left = BinaryOp(op=tok.lexeme, left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_additive(self) -> Expr:
        left = self._parse_multiplicative()
        while tok := self._match(TokenType.PLUS, TokenType.MINUS):
            right = self._parse_multiplicative()
            left = BinaryOp(op=tok.lexeme, left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_multiplicative(self) -> Expr:
        left = self._parse_unary()
        while tok := self._match(TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            right = self._parse_unary()
            left = BinaryOp(op=tok.lexeme, left=left, right=right, line=tok.line, col=tok.col)
        return left

    def _parse_unary(self) -> Expr:
        tok = self._current()
        # Cast `(type)expr`
        if tok.type == TokenType.LPAREN and self._is_type_start(1):
            self._advance()
            target_type = self._parse_type_spec()
            self._expect(TokenType.RPAREN, "Expected ')' in cast")
            expr = self._parse_unary()
            return CastExpr(target_type=target_type, expr=expr, line=tok.line, col=tok.col)

        if self._match(TokenType.SIZEOF):
            if self._match(TokenType.LPAREN):
                if self._is_type_start():
                    ts = self._parse_type_spec()
                    self._expect(TokenType.RPAREN, "Expected ')' after sizeof type")
                    return SizeofExpr(target=ts, line=tok.line, col=tok.col)
                expr = self._parse_expr()
                self._expect(TokenType.RPAREN, "Expected ')' after sizeof expr")
                return SizeofExpr(target=expr, line=tok.line, col=tok.col)
            return SizeofExpr(target=self._parse_unary(), line=tok.line, col=tok.col)

        if self._match(
            TokenType.PLUS_PLUS,
            TokenType.MINUS_MINUS,
            TokenType.PLUS,
            TokenType.MINUS,
            TokenType.NOT,
            TokenType.TILDE,
            TokenType.AMP,
            TokenType.STAR,
        ):
            operand = self._parse_unary()
            return UnaryOp(op=tok.lexeme, operand=operand, is_postfix=False, line=tok.line, col=tok.col)

        return self._parse_postfix()

    def _parse_postfix(self) -> Expr:
        expr = self._parse_primary()
        while True:
            tok = self._current()
            if self._match(TokenType.LPAREN):
                args: list[Expr] = []
                if not self._check(TokenType.RPAREN):
                    while True:
                        args.append(self._parse_assignment())
                        if not self._match(TokenType.COMMA):
                            break
                self._expect(TokenType.RPAREN, "Expected ')' after arguments")
                expr = CallExpr(callee=expr, args=args, line=tok.line, col=tok.col)
            elif self._match(TokenType.LBRACKET):
                idx = self._parse_expr()
                self._expect(TokenType.RBRACKET, "Expected ']'")
                expr = IndexExpr(array=expr, index=idx, line=tok.line, col=tok.col)
            elif self._match(TokenType.DOT):
                member = self._expect(TokenType.IDENT, "Expected member name after '.'")
                expr = MemberExpr(obj=expr, member=member.lexeme, is_arrow=False, line=tok.line, col=tok.col)
            elif self._match(TokenType.ARROW):
                member = self._expect(TokenType.IDENT, "Expected member name after '->'")
                expr = MemberExpr(obj=expr, member=member.lexeme, is_arrow=True, line=tok.line, col=tok.col)
            elif self._match(TokenType.PLUS_PLUS, TokenType.MINUS_MINUS):
                expr = UnaryOp(op=tok.lexeme, operand=expr, is_postfix=True, line=tok.line, col=tok.col)
            else:
                break
        return expr

    def _parse_primary(self) -> Expr:
        tok = self._current()
        if self._match(TokenType.INT_LIT):
            return Literal(value=tok.value, kind="int", line=tok.line, col=tok.col)
        if self._match(TokenType.FLOAT_LIT):
            return Literal(value=tok.value, kind="float", line=tok.line, col=tok.col)
        if self._match(TokenType.CHAR_LIT):
            return Literal(value=tok.value, kind="char", line=tok.line, col=tok.col)
        if self._match(TokenType.STRING_LIT):
            # Concatenate adjacent string literals as in C
            val = str(tok.value)
            while self._check(TokenType.STRING_LIT):
                val += str(self._advance().value)
            return Literal(value=val, kind="string", line=tok.line, col=tok.col)
        if self._match(TokenType.TRUE, TokenType.FALSE):
            return Literal(value=tok.value, kind="bool", line=tok.line, col=tok.col)
        if self._match(TokenType.NULL):
            return Literal(value=None, kind="null", line=tok.line, col=tok.col)
        if self._match(TokenType.IDENT):
            return Identifier(name=tok.lexeme, line=tok.line, col=tok.col)
        if self._match(TokenType.LPAREN):
            expr = self._parse_expr()
            self._expect(TokenType.RPAREN, "Expected ')' after expression")
            return expr
        raise ParserError(f"Unexpected token {tok.type.name} ({tok.lexeme!r})", tok.line, tok.col)
