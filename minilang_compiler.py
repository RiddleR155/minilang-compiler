"""
MiniLang++ Compiler Front-End
CS3045 Compiler Construction – Spring 2026
Implements: Lexical Analyzer, Parser (Recursive Descent), Semantic Analyzer, TAC Generator
"""

import re
import sys
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

# ─────────────────────────────────────────────
#  SECTION 1: TOKEN DEFINITIONS
# ─────────────────────────────────────────────

KEYWORDS = {'int', 'float', 'bool', 'if', 'else', 'while', 'return', 'true', 'false'}

TOKEN_PATTERNS = [
    ('FLOAT_LIT',  r'\d+\.\d+'),
    ('INT_LIT',    r'\d+'),
    ('BOOL_LIT',   r'\b(true|false)\b'),
    ('KEYWORD',    r'\b(int|float|bool|if|else|while|return)\b'),
    ('ID',         r'[A-Za-z_][A-Za-z0-9_]*'),
    ('OP',         r'==|!=|<=|>=|&&|\|\||[+\-*/=<>!]'),
    ('LPAREN',     r'\('),
    ('RPAREN',     r'\)'),
    ('LBRACE',     r'\{'),
    ('RBRACE',     r'\}'),
    ('SEMICOLON',  r';'),
    ('COMMA',      r','),
    ('SKIP',       r'[ \t\r]+'),
    ('NEWLINE',    r'\n'),
    ('COMMENT',    r'//[^\n]*'),
    ('MISMATCH',   r'.'),
]

@dataclass
class Token:
    type: str
    value: str
    line: int
    col: int

    def __repr__(self):
        return f"Token({self.type}, '{self.value}', L{self.line}:C{self.col})"


# ─────────────────────────────────────────────
#  SECTION 2: LEXICAL ANALYZER
# ─────────────────────────────────────────────

class LexerError(Exception):
    pass

class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.tokens: List[Token] = []
        self.errors: List[str] = []

    def tokenize(self) -> List[Token]:
        master = '|'.join(f'(?P<{name}>{pat})' for name, pat in TOKEN_PATTERNS)
        regex = re.compile(master)
        line, col_start = 1, 0

        for mo in regex.finditer(self.source):
            kind = mo.lastgroup
            value = mo.group()
            col = mo.start() - col_start + 1

            if kind == 'NEWLINE':
                line += 1
                col_start = mo.end()
                continue
            elif kind in ('SKIP', 'COMMENT'):
                continue
            elif kind == 'BOOL_LIT':
                self.tokens.append(Token('BOOL_LIT', value, line, col))
            elif kind == 'KEYWORD':
                self.tokens.append(Token('KEYWORD', value, line, col))
            elif kind == 'ID':
                self.tokens.append(Token('ID', value, line, col))
            elif kind == 'MISMATCH':
                self.errors.append(f"[Lexer Error] Invalid token '{value}' at L{line}:C{col}")
            else:
                self.tokens.append(Token(kind, value, line, col))

        self.tokens.append(Token('EOF', '', line, 0))
        return self.tokens

    def print_tokens(self):
        print("=" * 55)
        print(f"{'TYPE':<15} {'VALUE':<20} {'POS'}")
        print("=" * 55)
        for t in self.tokens:
            if t.type != 'EOF':
                print(f"{t.type:<15} {t.value:<20} L{t.line}:C{t.col}")
        if self.errors:
            print("\n--- LEXER ERRORS ---")
            for e in self.errors:
                print(e)


# ─────────────────────────────────────────────
#  SECTION 3: PARSE TREE NODES
# ─────────────────────────────────────────────

@dataclass
class ASTNode:
    kind: str
    children: List['ASTNode'] = field(default_factory=list)
    value: Any = None
    dtype: Optional[str] = None   # filled by semantic analyser

    def __repr__(self):
        return f"ASTNode({self.kind}, val={self.value}, dtype={self.dtype})"


# ─────────────────────────────────────────────
#  SECTION 4: RECURSIVE-DESCENT PARSER
# ─────────────────────────────────────────────

class ParseError(Exception):
    pass

class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
        self.errors: List[str] = []

    # ── helpers ──
    def peek(self) -> Token:
        return self.tokens[self.pos]

    def advance(self) -> Token:
        tok = self.tokens[self.pos]
        if tok.type != 'EOF':
            self.pos += 1
        return tok

    def expect(self, ttype: str, tvalue: str = None) -> Token:
        tok = self.peek()
        if tok.type != ttype and (tvalue is None or tok.value != tvalue):
            raise ParseError(
                f"[Syntax Error] Expected {ttype}{'(' + tvalue + ')' if tvalue else ''} "
                f"but got '{tok.value}' at L{tok.line}:C{tok.col}"
            )
        return self.advance()

    def match(self, ttype: str, tvalue: str = None) -> bool:
        tok = self.peek()
        if tok.type == ttype or (tvalue and tok.value == tvalue):
            return True
        return False

    def is_type(self) -> bool:
        return self.peek().type == 'KEYWORD' and self.peek().value in ('int', 'float', 'bool')

    # ── grammar rules ──
    def parse_program(self) -> ASTNode:
        node = ASTNode('Program')
        while self.peek().type != 'EOF':
            try:
                node.children.append(self.parse_function())
            except ParseError as e:
                self.errors.append(str(e))
                # error recovery: skip to next '}'
                while self.peek().type not in ('RBRACE', 'EOF'):
                    self.advance()
                if self.peek().type == 'RBRACE':
                    self.advance()
        return node

    def parse_function(self) -> ASTNode:
        ret_type = self.expect('KEYWORD').value
        name = self.expect('ID').value
        self.expect('LPAREN')
        params = self.parse_params()
        self.expect('RPAREN')
        body = self.parse_block()
        node = ASTNode('FuncDecl', children=[params, body], value=(name, ret_type))
        return node

    def parse_params(self) -> ASTNode:
        node = ASTNode('Params')
        if self.peek().type == 'RPAREN':
            return node
        node.children.append(self.parse_param())
        while self.peek().type == 'COMMA':
            self.advance()
            node.children.append(self.parse_param())
        return node

    def parse_param(self) -> ASTNode:
        ptype = self.expect('KEYWORD').value
        pname = self.expect('ID').value
        return ASTNode('Param', value=(pname, ptype))

    def parse_block(self) -> ASTNode:
        self.expect('LBRACE')
        node = ASTNode('Block')
        while self.peek().type not in ('RBRACE', 'EOF'):
            try:
                node.children.append(self.parse_statement())
            except ParseError as e:
                self.errors.append(str(e))
                while self.peek().type not in ('SEMICOLON', 'RBRACE', 'EOF'):
                    self.advance()
                if self.peek().type == 'SEMICOLON':
                    self.advance()
        self.expect('RBRACE')
        return node

    def parse_statement(self) -> ASTNode:
        tok = self.peek()
        if self.is_type():
            return self.parse_var_decl()
        elif tok.type == 'KEYWORD' and tok.value == 'if':
            return self.parse_if()
        elif tok.type == 'KEYWORD' and tok.value == 'while':
            return self.parse_while()
        elif tok.type == 'KEYWORD' and tok.value == 'return':
            return self.parse_return()
        elif tok.type == 'ID':
            return self.parse_assign_or_call()
        else:
            raise ParseError(f"[Syntax Error] Unexpected token '{tok.value}' at L{tok.line}:C{tok.col}")

    def parse_var_decl(self) -> ASTNode:
        vtype = self.advance().value
        vname = self.expect('ID').value
        init = None
        if self.peek().type == 'OP' and self.peek().value == '=':
            self.advance()
            init = self.parse_expr()
        self.expect('SEMICOLON')
        node = ASTNode('VarDecl', value=(vname, vtype))
        if init:
            node.children.append(init)
        return node

    def parse_assign_or_call(self) -> ASTNode:
        name = self.advance().value   # ID
        if self.peek().type == 'OP' and self.peek().value == '=':
            self.advance()
            expr = self.parse_expr()
            self.expect('SEMICOLON')
            return ASTNode('Assign', children=[expr], value=name)
        elif self.peek().type == 'LPAREN':
            call = self.parse_call_tail(name)
            self.expect('SEMICOLON')
            return call
        else:
            raise ParseError(f"[Syntax Error] Expected '=' or '(' after identifier '{name}'")

    def parse_if(self) -> ASTNode:
        self.advance()  # 'if'
        self.expect('LPAREN')
        cond = self.parse_expr()
        self.expect('RPAREN')
        then_b = self.parse_block()
        node = ASTNode('If', children=[cond, then_b])
        if self.peek().type == 'KEYWORD' and self.peek().value == 'else':
            self.advance()
            node.children.append(self.parse_block())
        return node

    def parse_while(self) -> ASTNode:
        self.advance()  # 'while'
        self.expect('LPAREN')
        cond = self.parse_expr()
        self.expect('RPAREN')
        body = self.parse_block()
        return ASTNode('While', children=[cond, body])

    def parse_return(self) -> ASTNode:
        self.advance()  # 'return'
        expr = self.parse_expr()
        self.expect('SEMICOLON')
        return ASTNode('Return', children=[expr])

    # ── expressions (precedence climbing) ──
    def parse_expr(self) -> ASTNode:
        return self.parse_logical_or()

    def parse_logical_or(self) -> ASTNode:
        left = self.parse_logical_and()
        while self.peek().type == 'OP' and self.peek().value == '||':
            op = self.advance().value
            right = self.parse_logical_and()
            left = ASTNode('BinOp', children=[left, right], value=op)
        return left

    def parse_logical_and(self) -> ASTNode:
        left = self.parse_equality()
        while self.peek().type == 'OP' and self.peek().value == '&&':
            op = self.advance().value
            right = self.parse_equality()
            left = ASTNode('BinOp', children=[left, right], value=op)
        return left

    def parse_equality(self) -> ASTNode:
        left = self.parse_relational()
        while self.peek().type == 'OP' and self.peek().value in ('==', '!='):
            op = self.advance().value
            right = self.parse_relational()
            left = ASTNode('BinOp', children=[left, right], value=op)
        return left

    def parse_relational(self) -> ASTNode:
        left = self.parse_additive()
        while self.peek().type == 'OP' and self.peek().value in ('<', '>', '<=', '>='):
            op = self.advance().value
            right = self.parse_additive()
            left = ASTNode('BinOp', children=[left, right], value=op)
        return left

    def parse_additive(self) -> ASTNode:
        left = self.parse_multiplicative()
        while self.peek().type == 'OP' and self.peek().value in ('+', '-'):
            op = self.advance().value
            right = self.parse_multiplicative()
            left = ASTNode('BinOp', children=[left, right], value=op)
        return left

    def parse_multiplicative(self) -> ASTNode:
        left = self.parse_unary()
        while self.peek().type == 'OP' and self.peek().value in ('*', '/'):
            op = self.advance().value
            right = self.parse_unary()
            left = ASTNode('BinOp', children=[left, right], value=op)
        return left

    def parse_unary(self) -> ASTNode:
        if self.peek().type == 'OP' and self.peek().value == '!':
            op = self.advance().value
            operand = self.parse_primary()
            return ASTNode('UnaryOp', children=[operand], value=op)
        return self.parse_primary()

    def parse_primary(self) -> ASTNode:
        tok = self.peek()
        if tok.type == 'INT_LIT':
            self.advance()
            return ASTNode('Literal', value=int(tok.value), dtype='int')
        elif tok.type == 'FLOAT_LIT':
            self.advance()
            return ASTNode('Literal', value=float(tok.value), dtype='float')
        elif tok.type == 'BOOL_LIT':
            self.advance()
            return ASTNode('Literal', value=tok.value, dtype='bool')
        elif tok.type == 'ID':
            name = self.advance().value
            if self.peek().type == 'LPAREN':
                return self.parse_call_tail(name)
            return ASTNode('Var', value=name)
        elif tok.type == 'LPAREN':
            self.advance()
            expr = self.parse_expr()
            self.expect('RPAREN')
            return expr
        else:
            raise ParseError(f"[Syntax Error] Unexpected primary token '{tok.value}' at L{tok.line}:C{tok.col}")

    def parse_call_tail(self, name: str) -> ASTNode:
        self.expect('LPAREN')
        args = ASTNode('Args')
        if self.peek().type != 'RPAREN':
            args.children.append(self.parse_expr())
            while self.peek().type == 'COMMA':
                self.advance()
                args.children.append(self.parse_expr())
        self.expect('RPAREN')
        return ASTNode('Call', children=[args], value=name)

    def parse(self) -> ASTNode:
        tree = self.parse_program()
        return tree

    def print_tree(self, node: ASTNode, indent: int = 0):
        prefix = "  " * indent
        label = f"{node.kind}"
        if node.value is not None:
            label += f"  [{node.value}]"
        if node.dtype:
            label += f"  : {node.dtype}"
        print(prefix + label)
        for child in node.children:
            self.print_tree(child, indent + 1)


# ─────────────────────────────────────────────
#  SECTION 5: SYMBOL TABLE
# ─────────────────────────────────────────────

@dataclass
class Symbol:
    name: str
    dtype: str
    kind: str          # 'var' | 'func'
    initialized: bool = False
    params: List[str] = field(default_factory=list)   # param types for funcs

class SymbolTable:
    def __init__(self, parent=None, scope_name: str = 'global'):
        self.parent = parent
        self.scope_name = scope_name
        self.symbols: Dict[str, Symbol] = {}
        self.children: List['SymbolTable'] = []

    def declare(self, sym: Symbol) -> bool:
        if sym.name in self.symbols:
            return False   # already declared in this scope
        self.symbols[sym.name] = sym
        return True

    def lookup(self, name: str) -> Optional[Symbol]:
        if name in self.symbols:
            return self.symbols[name]
        if self.parent:
            return self.parent.lookup(name)
        return None

    def print_table(self, indent: int = 0):
        pad = "  " * indent
        print(f"{pad}Scope: {self.scope_name}")
        print(f"{pad}{'Name':<15} {'Kind':<8} {'Type':<10} {'Init'}")
        print(f"{pad}{'-'*45}")
        for sym in self.symbols.values():
            init = 'Yes' if sym.initialized else 'No'
            print(f"{pad}{sym.name:<15} {sym.kind:<8} {sym.dtype:<10} {init}")
        for child in self.children:
            child.print_table(indent + 1)


# ─────────────────────────────────────────────
#  SECTION 6: SEMANTIC ANALYZER
# ─────────────────────────────────────────────

class SemanticError(Exception):
    pass

class SemanticAnalyzer:
    def __init__(self):
        self.global_scope = SymbolTable(scope_name='global')
        self.current_scope = self.global_scope
        self.errors: List[str] = []
        self.current_func_return: Optional[str] = None

    def error(self, msg: str):
        self.errors.append(f"[Semantic Error] {msg}")

    def enter_scope(self, name: str):
        child = SymbolTable(parent=self.current_scope, scope_name=name)
        self.current_scope.children.append(child)
        self.current_scope = child

    def exit_scope(self):
        self.current_scope = self.current_scope.parent

    def analyze(self, node: ASTNode):
        method = f'visit_{node.kind}'
        visitor = getattr(self, method, self.generic_visit)
        visitor(node)

    def generic_visit(self, node: ASTNode):
        for child in node.children:
            self.analyze(child)

    def visit_Program(self, node: ASTNode):
        for child in node.children:
            self.analyze(child)

    def visit_FuncDecl(self, node: ASTNode):
        name, ret_type = node.value
        params_node, body_node = node.children
        param_types = [child.value[1] for child in params_node.children]

        sym = Symbol(name=name, dtype=ret_type, kind='func',
                     initialized=True, params=param_types)
        if not self.current_scope.declare(sym):
            self.error(f"Function '{name}' already declared in this scope.")

        self.enter_scope(f'func:{name}')
        self.current_func_return = ret_type

        for param in params_node.children:
            pname, ptype = param.value
            psym = Symbol(name=pname, dtype=ptype, kind='var', initialized=True)
            if not self.current_scope.declare(psym):
                self.error(f"Duplicate parameter '{pname}' in function '{name}'.")

        self.analyze(body_node)
        self.current_func_return = None
        self.exit_scope()

    def visit_VarDecl(self, node: ASTNode):
        vname, vtype = node.value
        sym = Symbol(name=vname, dtype=vtype, kind='var')
        if not self.current_scope.declare(sym):
            self.error(f"Variable '{vname}' already declared in this scope.")
            return
        if node.children:
            init_type = self.resolve_expr(node.children[0])
            if init_type and not self.type_compatible(vtype, init_type):
                self.error(f"Cannot assign '{init_type}' to variable '{vname}' of type '{vtype}'.")
            else:
                sym.initialized = True

    def visit_Assign(self, node: ASTNode):
        name = node.value
        sym = self.current_scope.lookup(name)
        if not sym:
            self.error(f"Undeclared variable '{name}'.")
            return
        rhs_type = self.resolve_expr(node.children[0])
        if rhs_type and not self.type_compatible(sym.dtype, rhs_type):
            self.error(f"Type mismatch: cannot assign '{rhs_type}' to '{name}' of type '{sym.dtype}'.")
        else:
            sym.initialized = True

    def visit_If(self, node: ASTNode):
        cond_type = self.resolve_expr(node.children[0])
        if cond_type and cond_type not in ('bool', 'int'):
            self.error(f"Condition in 'if' must be bool or int, got '{cond_type}'.")
        self.enter_scope('if-then')
        self.analyze(node.children[1])
        self.exit_scope()
        if len(node.children) == 3:
            self.enter_scope('if-else')
            self.analyze(node.children[2])
            self.exit_scope()

    def visit_While(self, node: ASTNode):
        cond_type = self.resolve_expr(node.children[0])
        if cond_type and cond_type not in ('bool', 'int'):
            self.error(f"Condition in 'while' must be bool or int, got '{cond_type}'.")
        self.enter_scope('while-body')
        self.analyze(node.children[1])
        self.exit_scope()

    def visit_Return(self, node: ASTNode):
        ret_type = self.resolve_expr(node.children[0])
        if self.current_func_return and ret_type:
            if not self.type_compatible(self.current_func_return, ret_type):
                self.error(f"Return type mismatch: expected '{self.current_func_return}', got '{ret_type}'.")

    def visit_Block(self, node: ASTNode):
        for child in node.children:
            self.analyze(child)

    # ── expression type resolution ──
    def resolve_expr(self, node: ASTNode) -> Optional[str]:
        if node.kind == 'Literal':
            node.dtype = node.dtype
            return node.dtype
        elif node.kind == 'Var':
            sym = self.current_scope.lookup(node.value)
            if not sym:
                self.error(f"Undeclared identifier '{node.value}'.")
                return None
            if not sym.initialized:
                self.error(f"Variable '{node.value}' used before initialization.")
            node.dtype = sym.dtype
            return sym.dtype
        elif node.kind == 'BinOp':
            return self.resolve_binop(node)
        elif node.kind == 'UnaryOp':
            t = self.resolve_expr(node.children[0])
            if node.value == '!' and t != 'bool':
                self.error(f"Unary '!' requires bool, got '{t}'.")
            node.dtype = 'bool'
            return 'bool'
        elif node.kind == 'Call':
            return self.resolve_call(node)
        return None

    def resolve_binop(self, node: ASTNode) -> Optional[str]:
        lt = self.resolve_expr(node.children[0])
        rt = self.resolve_expr(node.children[1])
        op = node.value
        if lt is None or rt is None:
            return None
        comparison_ops = {'==', '!=', '<', '>', '<=', '>=', '&&', '||'}
        arithmetic_ops = {'+', '-', '*', '/'}
        if op in comparison_ops:
            if lt != rt:
                self.error(f"Operator '{op}': type mismatch '{lt}' vs '{rt}'.")
            node.dtype = 'bool'
            return 'bool'
        elif op in arithmetic_ops:
            result = self.arithmetic_type(lt, rt, op)
            if result is None:
                self.error(f"Operator '{op}' not applicable to types '{lt}' and '{rt}'.")
            node.dtype = result
            return result
        return None

    def arithmetic_type(self, t1: str, t2: str, op: str) -> Optional[str]:
        numeric = {'int', 'float'}
        if t1 in numeric and t2 in numeric:
            return 'float' if 'float' in (t1, t2) else 'int'
        return None

    def resolve_call(self, node: ASTNode) -> Optional[str]:
        fname = node.value
        sym = self.current_scope.lookup(fname)
        if not sym:
            self.error(f"Undeclared function '{fname}'.")
            return None
        if sym.kind != 'func':
            self.error(f"'{fname}' is not a function.")
            return None
        args = node.children[0].children
        if len(args) != len(sym.params):
            self.error(f"Function '{fname}' expects {len(sym.params)} argument(s), got {len(args)}.")
        else:
            for i, (arg, param_type) in enumerate(zip(args, sym.params)):
                at = self.resolve_expr(arg)
                if at and not self.type_compatible(param_type, at):
                    self.error(f"Argument {i+1} of '{fname}': expected '{param_type}', got '{at}'.")
        node.dtype = sym.dtype
        return sym.dtype

    def type_compatible(self, target: str, src: str) -> bool:
        if target == src:
            return True
        # int can receive int; float can receive int (widening)
        if target == 'float' and src == 'int':
            return True
        return False


# ─────────────────────────────────────────────
#  SECTION 7: THREE-ADDRESS CODE GENERATOR
# ─────────────────────────────────────────────

class TACGenerator:
    def __init__(self):
        self.code: List[str] = []
        self.temp_count = 0
        self.label_count = 0

    def new_temp(self) -> str:
        self.temp_count += 1
        return f"t{self.temp_count}"

    def new_label(self) -> str:
        self.label_count += 1
        return f"L{self.label_count}"

    def emit(self, instr: str):
        self.code.append(instr)

    def gen(self, node: ASTNode) -> Optional[str]:
        method = f'gen_{node.kind}'
        visitor = getattr(self, method, None)
        if visitor:
            return visitor(node)
        return None

    def gen_Program(self, node):
        for child in node.children:
            self.gen(child)

    def gen_FuncDecl(self, node):
        name, ret_type = node.value
        self.emit(f"\nfunc_begin {name}")
        params_node, body_node = node.children
        for param in params_node.children:
            pname, ptype = param.value
            self.emit(f"  param {ptype} {pname}")
        self.gen(body_node)
        self.emit(f"func_end {name}")

    def gen_Block(self, node):
        for child in node.children:
            self.gen(child)

    def gen_VarDecl(self, node):
        vname, vtype = node.value
        if node.children:
            val = self.gen(node.children[0])
            self.emit(f"  {vname} = {val}")
        else:
            self.emit(f"  {vname} = _undef_")

    def gen_Assign(self, node):
        val = self.gen(node.children[0])
        self.emit(f"  {node.value} = {val}")

    def gen_Return(self, node):
        val = self.gen(node.children[0])
        self.emit(f"  return {val}")

    def gen_If(self, node):
        cond = self.gen(node.children[0])
        else_lbl = self.new_label()
        end_lbl = self.new_label()
        self.emit(f"  ifFalse {cond} goto {else_lbl}")
        self.gen(node.children[1])
        self.emit(f"  goto {end_lbl}")
        self.emit(f"{else_lbl}:")
        if len(node.children) == 3:
            self.gen(node.children[2])
        self.emit(f"{end_lbl}:")

    def gen_While(self, node):
        start_lbl = self.new_label()
        end_lbl = self.new_label()
        self.emit(f"{start_lbl}:")
        cond = self.gen(node.children[0])
        self.emit(f"  ifFalse {cond} goto {end_lbl}")
        self.gen(node.children[1])
        self.emit(f"  goto {start_lbl}")
        self.emit(f"{end_lbl}:")

    def gen_BinOp(self, node) -> str:
        lt = self.gen(node.children[0])
        rt = self.gen(node.children[1])
        t = self.new_temp()
        self.emit(f"  {t} = {lt} {node.value} {rt}")
        return t

    def gen_UnaryOp(self, node) -> str:
        operand = self.gen(node.children[0])
        t = self.new_temp()
        self.emit(f"  {t} = {node.value}{operand}")
        return t

    def gen_Literal(self, node) -> str:
        return str(node.value)

    def gen_Var(self, node) -> str:
        return node.value

    def gen_Call(self, node) -> str:
        args = node.children[0].children
        arg_vals = [self.gen(a) for a in args]
        for v in arg_vals:
            self.emit(f"  push {v}")
        t = self.new_temp()
        self.emit(f"  {t} = call {node.value}, {len(arg_vals)}")
        return t


# ─────────────────────────────────────────────
#  SECTION 8: DRIVER / TEST
# ─────────────────────────────────────────────

SAMPLE_SOURCE = """
int max(int a, int b) {
    if (a > b) {
        return a;
    } else {
        return b;
    }
}

int main() {
    int x = 10;
    int y = 20;
    int z = max(x, y);
    return 0;
}
"""

def run_compiler(source: str):
    print("\n" + "="*60)
    print("  MiniLang++ Compiler Front-End")
    print("="*60)

    # Phase 1: Lexical Analysis
    print("\n>>> PHASE 1: LEXICAL ANALYSIS\n")
    lexer = Lexer(source)
    tokens = lexer.tokenize()
    lexer.print_tokens()

    # Phase 2: Parsing
    print("\n>>> PHASE 2: SYNTAX ANALYSIS (Parse Tree)\n")
    parser = Parser(tokens)
    tree = parser.parse()
    parser.print_tree(tree)
    if parser.errors:
        print("\n--- PARSER ERRORS ---")
        for e in parser.errors:
            print(e)

    # Phase 3: Semantic Analysis
    print("\n>>> PHASE 3: SEMANTIC ANALYSIS\n")
    sem = SemanticAnalyzer()
    sem.analyze(tree)
    print("Symbol Tables:")
    sem.global_scope.print_table()
    if sem.errors:
        print("\n--- SEMANTIC ERRORS ---")
        for e in sem.errors:
            print(e)
    else:
        print("\nNo semantic errors detected.")

    # Phase 4: TAC Generation
    print("\n>>> PHASE 4: THREE-ADDRESS CODE\n")
    tac = TACGenerator()
    tac.gen(tree)
    for line in tac.code:
        print(line)

    return lexer, parser, sem, tac, tree


if __name__ == '__main__':
    run_compiler(SAMPLE_SOURCE)
