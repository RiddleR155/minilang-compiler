# MiniLang Compiler (Python)

A compiler front-end for a custom language called **MiniLang**, built in Python as part of a Compiler Construction course assignment. Implements the core stages of a compiler front-end: lexical analysis, parsing, and semantic analysis.

## 🧩 What it does

Given source code written in MiniLang, the compiler:

1. **Lexical Analysis (Lexer)** — tokenizes raw source code into a stream of meaningful tokens (keywords, identifiers, literals, operators, etc.), catching invalid tokens along the way.
2. **Parsing (Parser)** — consumes the token stream and builds a parse tree / AST based on MiniLang's grammar, validating syntactic structure.
3. **Semantic Analysis** — walks the parse tree to catch semantic errors (type mismatches, undeclared variables, scope violations) that pure syntax checking can't catch.

## 🛠️ Tech Stack

- Python 3
- No external dependencies — pure Python implementation

## 📦 Getting Started

Clone the repo:

```bash
git clone https://github.com/RiddleR155/minilang-compiler.git
cd minilang-compiler
```

Run the compiler on a MiniLang source file:

```

## 📁 Project Structure

```
├── MiniLang Report. docx
├── MiniLang_Compiler.py                 # Entry point
```

## 🎓 Context

Built as coursework for Compiler Construction, covering grammar design, tokenization, recursive-descent parsing, and semantic validation for a custom language.

## 📝 License

Open for personal/academic reference.
